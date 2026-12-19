"""Module 2: ASD-Adapted Emotion Analysis Agent (AEA).

Supports soft-ensembling of two ASD-fine-tuned Vision Transformer backbones
(Swin-Tiny + FER-Pretrained ViT trained on FER-Autism), maps raw expressions
onto FocusLearn's 5 pedagogical states (Happy, Neutral, Bored, Confused,
Frustrated), and applies 3-second temporal moving-average smoothing.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Deque, Dict, Iterable, Optional, Tuple

import cv2
import numpy as np
import timm
import torch
from PIL import Image
from torchvision import transforms
from transformers import AutoModelForImageClassification

from app.core.config import EmotionConfig

RAW_TO_PEDAGOGICAL_MAP: Dict[str, str] = {
    "joy": "Happy",
    "happy": "Happy",
    "natural": "Neutral",
    "neutral": "Neutral",
    "sadness": "Bored",
    "sad": "Bored",
    "fear": "Confused",
    "surprise": "Confused",
    "anger": "Frustrated",
    "angry": "Frustrated",
}


@dataclass
class EmotionResult:
    """Structured affective output emitted by the Emotion Analysis Agent."""

    dominant_raw_emotion: str
    raw_probs: Dict[str, float]
    pedagogical_state: str
    pedagogical_probs: Dict[str, float]
    confidence: float
    window_frames: int
    latency_ms: float

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def map_raw_to_pedagogical(
    raw_probs: Dict[str, float],
    pedagogical_states: Tuple[str, ...] = ("Happy", "Neutral", "Bored", "Confused", "Frustrated"),
) -> Dict[str, float]:
    """Aggregate raw ASD FER class probabilities into the 5 pedagogical states."""
    mapped: Dict[str, float] = {state: 0.0 for state in pedagogical_states}
    for raw_label, prob in raw_probs.items():
        target = RAW_TO_PEDAGOGICAL_MAP.get(raw_label.strip().lower(), "Neutral")
        if target in mapped:
            mapped[target] += float(prob)

    total = sum(mapped.values())
    if total > 1e-8:
        mapped = {k: v / total for k, v in mapped.items()}
    else:
        mapped["Neutral"] = 1.0
    return mapped


class TemporalEmotionSmoother:
    """3-second moving-average buffer preventing transient expression flicker."""

    def __init__(self, window_size: int = 72) -> None:
        self.window_size = max(1, int(window_size))
        self._buffer: Deque[Dict[str, float]] = deque(maxlen=self.window_size)

    def reset(self) -> None:
        self._buffer.clear()

    @property
    def count(self) -> int:
        return len(self._buffer)

    def update(self, probs: Dict[str, float]) -> Dict[str, float]:
        """Push current frame probabilities and return temporally smoothed distribution."""
        self._buffer.append({k: float(v) for k, v in probs.items()})
        keys = list(self._buffer[0].keys())
        averaged = {
            k: sum(frame.get(k, 0.0) for frame in self._buffer) / len(self._buffer)
            for k in keys
        }
        total = sum(averaged.values())
        if total > 1e-8:
            averaged = {k: v / total for k, v in averaged.items()}
        return averaged


def crop_face_with_padding(
    bgr_frame: np.ndarray,
    bbox: Optional[Tuple[int, int, int, int]],
    pad_ratio: float = 0.15,
) -> np.ndarray:
    """Extract padded face crop from BGR frame, falling back to full frame."""
    if bbox is None:
        return bgr_frame
    h, w = bgr_frame.shape[:2]
    x1, y1, x2, y2 = bbox
    bw, bh = max(1, x2 - x1), max(1, y2 - y1)
    px, py = int(bw * pad_ratio), int(bh * pad_ratio)
    cx1, cy1 = max(0, x1 - px), max(0, y1 - py)
    cx2, cy2 = min(w, x2 + px), min(h, y2 + py)
    crop = bgr_frame[cy1:cy2, cx1:cx2]
    return crop if crop.size > 0 else bgr_frame


def _remap_vit_state_dict(
    state_dict: Dict[str, torch.Tensor],
    target_keys: Iterable[str],
) -> Dict[str, torch.Tensor]:
    """Map legacy transformers 4.x ViT keys to 5.x layer naming when needed."""
    target_set = set(target_keys)
    if not any(k.startswith("vit.layers.") for k in target_set):
        return state_dict

    remapped: Dict[str, torch.Tensor] = {}
    replacements = (
        ("vit.encoder.layer.", "vit.layers."),
        (".attention.attention.query.", ".attention.q_proj."),
        (".attention.attention.key.", ".attention.k_proj."),
        (".attention.attention.value.", ".attention.v_proj."),
        (".attention.output.dense.", ".attention.o_proj."),
        (".intermediate.dense.", ".mlp.fc1."),
        (".output.dense.", ".mlp.fc2."),
    )
    for k, v in state_dict.items():
        new_k = k
        for old_sub, new_sub in replacements:
            new_k = new_k.replace(old_sub, new_sub)
        remapped[new_k] = v
    return remapped


class EmotionAnalysisAgent:
    """Agent 2: ASD-adapted Facial Emotion Recognition with temporal smoothing."""

    def __init__(
        self,
        config: Optional[EmotionConfig] = None,
        device: Optional[str] = None,
        mode: Optional[str] = None,
    ) -> None:
        self.config = config or EmotionConfig()
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.mode = (mode or self.config.default_mode).lower()
        if self.mode not in {"ensemble", "swin", "vit"}:
            raise ValueError(f"Unsupported mode '{self.mode}'. Use 'ensemble', 'swin', or 'vit'.")

        self.swin_model = None
        self.vit_model = None
        self.classes: Tuple[str, ...] = ()

        if self.mode in {"ensemble", "swin"}:
            swin_path = Path(self.config.swin_checkpoint_path)
            if not swin_path.exists():
                raise FileNotFoundError(f"Swin checkpoint not found at {swin_path}")
            swin_ckpt = torch.load(swin_path, map_location=self.device, weights_only=True)
            self.classes = tuple(swin_ckpt["classes"])
            backbone = swin_ckpt.get("backbone", self.config.backbone_name)
            self.swin_model = timm.create_model(backbone, pretrained=False, num_classes=len(self.classes))
            self.swin_model.load_state_dict(swin_ckpt["model_state_dict"])
            self.swin_model.to(self.device).eval()

        if self.mode in {"ensemble", "vit"}:
            vit_path = Path(self.config.vit_checkpoint_path)
            if not vit_path.exists():
                raise FileNotFoundError(f"FER-ViT checkpoint not found at {vit_path}")
            vit_ckpt = torch.load(vit_path, map_location=self.device, weights_only=True)
            vit_classes = tuple(vit_ckpt["classes"])
            if self.classes and self.classes != vit_classes:
                raise ValueError(f"Class order mismatch: {self.classes} vs {vit_classes}")
            self.classes = vit_classes
            self.vit_model = AutoModelForImageClassification.from_pretrained(
                vit_ckpt["pretrained_id"],
                num_labels=len(self.classes),
                ignore_mismatched_sizes=True,
                local_files_only=True,
            )
            vit_state = _remap_vit_state_dict(
                vit_ckpt["model_state_dict"],
                self.vit_model.state_dict().keys(),
            )
            self.vit_model.load_state_dict(vit_state)
            self.vit_model.to(self.device).eval()

        size = self.config.input_size
        self.tf_swin = transforms.Compose(
            [
                transforms.Resize((size, size)),
                transforms.ToTensor(),
                transforms.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225)),
            ]
        )
        self.tf_vit = transforms.Compose(
            [
                transforms.Resize((size, size)),
                transforms.ToTensor(),
                transforms.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5)),
            ]
        )
        self.smoother = TemporalEmotionSmoother(window_size=self.config.smoothing_window_frames)

    def reset_smoother(self) -> None:
        self.smoother.reset()

    @torch.no_grad()
    def classify_frame(
        self,
        bgr_frame: np.ndarray,
        bbox: Optional[Tuple[int, int, int, int]] = None,
        use_smoothing: bool = True,
    ) -> EmotionResult:
        """Classify emotion from an ephemeral BGR frame and return smoothed pedagogical state."""
        t0 = time.perf_counter()
        if bgr_frame is None or bgr_frame.size == 0:
            neutral_probs = {s: (1.0 if s == "Neutral" else 0.0) for s in self.config.pedagogical_states}
            return EmotionResult(
                dominant_raw_emotion="Natural",
                raw_probs={c: (1.0 if c.lower() == "natural" else 0.0) for c in self.classes},
                pedagogical_state="Neutral",
                pedagogical_probs=neutral_probs,
                confidence=0.0,
                window_frames=self.smoother.count,
                latency_ms=0.0,
            )

        face_bgr = crop_face_with_padding(bgr_frame, bbox)
        pil_img = Image.fromarray(cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB))

        probs_sum = torch.zeros(len(self.classes), dtype=torch.float32)
        active_models = 0

        if self.swin_model is not None:
            x1 = self.tf_swin(pil_img).unsqueeze(0).to(self.device)
            with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda")):
                logits1 = self.swin_model(x1)
            probs_sum += torch.softmax(logits1.float(), dim=1).squeeze(0).cpu()
            active_models += 1

        if self.vit_model is not None:
            x2 = self.tf_vit(pil_img).unsqueeze(0).to(self.device)
            with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda")):
                logits2 = self.vit_model(pixel_values=x2).logits
            probs_sum += torch.softmax(logits2.float(), dim=1).squeeze(0).cpu()
            active_models += 1

        probs_tensor = probs_sum / max(1, active_models)
        probs_tensor = probs_tensor / probs_tensor.sum().clamp_min(1e-8)
        raw_probs = {cls_name: float(probs_tensor[i].item()) for i, cls_name in enumerate(self.classes)}
        dominant_raw = max(raw_probs.items(), key=lambda kv: kv[1])[0]

        pedagogical_raw = map_raw_to_pedagogical(raw_probs, self.config.pedagogical_states)
        pedagogical_final = self.smoother.update(pedagogical_raw) if use_smoothing else pedagogical_raw
        pedagogical_state, confidence = max(pedagogical_final.items(), key=lambda kv: kv[1])
        latency_ms = (time.perf_counter() - t0) * 1000.0

        return EmotionResult(
            dominant_raw_emotion=dominant_raw,
            raw_probs=raw_probs,
            pedagogical_state=pedagogical_state,
            pedagogical_probs=pedagogical_final,
            confidence=float(confidence),
            window_frames=self.smoother.count if use_smoothing else 1,
            latency_ms=latency_ms,
        )
