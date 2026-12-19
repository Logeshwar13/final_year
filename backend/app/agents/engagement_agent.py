"""Module 3: Engagement Assessment Agent (EAA) with DTransformer + ASD Multimodal Fusion.

Maintains a 3-second sliding buffer (72 frames @ 24 FPS) of cropped facial frames,
AMA visual attention telemetry, and AEA pedagogical emotion distributions.
Fuses DTransformer (PANet + STformer) spatio-temporal scoring with calibrated
attention and ASD affective valence into a unified Engagement Score (0-100).
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Deque, Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch

from app.agents.attention_agent import AttentionResult
from app.agents.emotion_agent import EmotionResult, crop_face_with_padding
from app.core.config import CHECKPOINTS_DIR, EngagementConfig
from app.models.dtransformer import DTransformer

ENGAGEMENT_BAND_NAMES = ("0: Very Low", "1: Low", "2: High", "3: Very High")

PEDAGOGICAL_ENGAGEMENT_VALENCE: Dict[str, float] = {
    "Happy": 95.0,
    "Neutral": 80.0,
    "Confused": 38.0,
    "Bored": 30.0,
    "Frustrated": 18.0,
}


@dataclass
class BufferedObservation:
    """Single-frame multimodal entry held inside the 3-second sliding buffer."""

    frame_rgb_112: np.ndarray
    attention: AttentionResult
    emotion: EmotionResult
    ui_recently_active: bool = False


@dataclass
class EngagementResult:
    """Composite spatio-temporal engagement evaluation emitted by EAA."""

    engagement_score: float
    engagement_band: str
    dtransformer_level: int
    dtransformer_label: str
    dtransformer_score: float
    dtransformer_probs: List[float]
    attention_component: float
    affect_component: float
    temporal_stability_component: float
    dominant_emotion: str
    intervention_recommended: bool
    reason: str
    buffer_frames: int
    latency_ms: float

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


class EngagementAssessmentAgent:
    """Agent 3: Fuses DTransformer spatio-temporal tubes with AMA & AEA telemetry."""

    def __init__(
        self,
        config: Optional[EngagementConfig] = None,
        checkpoint_path: Optional[Path] = None,
        device: Optional[str] = None,
    ) -> None:
        self.config = config or EngagementConfig()
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))

        self.model = DTransformer(max_frames=self.config.tube_sample_frames).to(self.device)
        self.has_trained_weights = False

        candidate_paths = (
            [checkpoint_path]
            if checkpoint_path is not None
            else [
                self.config.dtransformer_checkpoint_path,
                CHECKPOINTS_DIR / "dtransformer_asd.pt",
            ]
        )
        for path in candidate_paths:
            if path is not None and Path(path).exists():
                ckpt = torch.load(path, map_location=self.device, weights_only=True)
                self.model.load_state_dict(ckpt["model_state_dict"])
                self.has_trained_weights = True
                break

        self.model.eval()
        self._buffer: Deque[BufferedObservation] = deque(maxlen=self.config.buffer_window_frames)
        self._frames_since_eval = 0

    def reset(self) -> None:
        self._buffer.clear()
        self._frames_since_eval = 0

    @property
    def buffer_count(self) -> int:
        return len(self._buffer)

    def push_frame(
        self,
        bgr_frame: np.ndarray,
        attention: AttentionResult,
        emotion: EmotionResult,
        ui_recently_active: bool = False,
    ) -> None:
        """Append one synchronized frame + AMA/AEA outputs into the ephemeral 3s buffer."""
        face_bgr = crop_face_with_padding(bgr_frame, attention.bbox, pad_ratio=0.15)
        resized = cv2.resize(
            face_bgr,
            (self.config.frame_size, self.config.frame_size),
            interpolation=cv2.INTER_AREA,
        )
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        self._buffer.append(
            BufferedObservation(
                frame_rgb_112=rgb,
                attention=attention,
                emotion=emotion,
                ui_recently_active=ui_recently_active,
            )
        )
        self._frames_since_eval += 1

    def should_evaluate(self) -> bool:
        """Matches Report Section 3.3.1: evaluate every 1.5s once sufficient context exists."""
        if len(self._buffer) < self.config.tube_sample_frames:
            return False
        return self._frames_since_eval >= self.config.eval_stride_frames

    def _sample_tube_tensor(self) -> torch.Tensor:
        """Sample T evenly spaced frames from the 3s buffer as (1, T, 3, H, W)."""
        obs = list(self._buffer)
        indices = np.linspace(0, len(obs) - 1, self.config.tube_sample_frames, dtype=int)
        frames = []
        for idx in indices:
            t = torch.from_numpy(obs[idx].frame_rgb_112).permute(2, 0, 1).float() / 255.0
            frames.append((t - 0.5) / 0.5)
        return torch.stack(frames, dim=0).unsqueeze(0).to(self.device)

    @torch.no_grad()
    def assess(self) -> EngagementResult:
        """Compute multimodal ASD Engagement Score over the current sliding buffer."""
        t0 = time.perf_counter()
        self._frames_since_eval = 0

        if not self._buffer:
            return EngagementResult(
                engagement_score=0.0,
                engagement_band="Low",
                dtransformer_level=0,
                dtransformer_label=ENGAGEMENT_BAND_NAMES[0],
                dtransformer_score=0.0,
                dtransformer_probs=[1.0, 0.0, 0.0, 0.0],
                attention_component=0.0,
                affect_component=0.0,
                temporal_stability_component=0.0,
                dominant_emotion="Neutral",
                intervention_recommended=True,
                reason="No buffered frames available",
                buffer_frames=0,
                latency_ms=0.0,
            )

        obs = list(self._buffer)
        tube = self._sample_tube_tensor()
        with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda")):
            logits, cont_score, _ = self.model(tube)
        probs = torch.softmax(logits.float(), dim=-1).squeeze(0).cpu()
        dt_probs = [float(probs[i].item()) for i in range(4)]
        dt_level = int(torch.argmax(probs).item())
        dt_score = float(cont_score.item())

        # 1. Attention component (mean AMA score + active UI interaction boost)
        att_scores = [o.attention.attention_score for o in obs]
        face_ratio = sum(1 for o in obs if o.attention.face_detected) / len(obs)
        ui_active_ratio = sum(1 for o in obs if o.ui_recently_active) / len(obs)
        attention_component = float(np.mean(att_scores))
        if ui_active_ratio > 0.3 and attention_component < 75.0:
            attention_component = min(75.0, attention_component + 10.0)

        # 2. Affective valence component (from latest smoothed AEA emotion distribution)
        latest_emo = obs[-1].emotion
        affect_component = sum(
            float(prob) * PEDAGOGICAL_ENGAGEMENT_VALENCE.get(state, 70.0)
            for state, prob in latest_emo.pedagogical_probs.items()
        )

        # 3. Spatio-temporal component (DTransformer + blink/staring stability)
        blink_ratio = sum(1 for o in obs if o.attention.blink_detected) / len(obs)
        blink_penalty = 20.0 if blink_ratio > 0.45 else 0.0
        temporal_component = float(np.clip(dt_score - blink_penalty, 0.0, 100.0))

        # Multimodal fusion
        engagement_score = (
            self.config.attention_weight * attention_component
            + self.config.affect_weight * affect_component
            + self.config.temporal_weight * temporal_component
        )

        # Cognitive detachment guard: looking at screen while clearly Confused/Frustrated/Bored
        dom_emo = latest_emo.pedagogical_state
        dom_conf = latest_emo.confidence
        negative_affect_active = dom_emo in {"Bored", "Confused", "Frustrated"} and dom_conf >= 0.42
        if negative_affect_active and engagement_score >= self.config.low_threshold:
            engagement_score = min(engagement_score, 48.0)

        if face_ratio < 0.4:
            engagement_score = min(engagement_score, 35.0)

        engagement_score = float(np.clip(engagement_score, 0.0, 100.0))
        if engagement_score >= self.config.high_threshold:
            band = "High"
        elif engagement_score >= self.config.low_threshold:
            band = "Medium"
        else:
            band = "Low"

        intervention_recommended = (engagement_score < self.config.low_threshold) or negative_affect_active

        if face_ratio < 0.4:
            reason = "Frequent face occlusion or out-of-frame posture"
        elif dom_emo == "Frustrated" and negative_affect_active:
            reason = "Sustained frustration detected (calming pause recommended)"
        elif dom_emo == "Confused" and negative_affect_active:
            reason = "Sustained confusion detected despite visual gaze (simplified visual aid recommended)"
        elif dom_emo == "Bored" and negative_affect_active:
            reason = "Sustained boredom / low arousal (interactive animation recommended)"
        elif attention_component < self.config.low_threshold:
            reason = "Visual attention drop with neutral affect (gentle mini-game recommended)"
        elif band == "High":
            reason = "Sustained visual attention and positive/calm engagement"
        else:
            reason = "Moderate steady engagement"

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return EngagementResult(
            engagement_score=engagement_score,
            engagement_band=band,
            dtransformer_level=dt_level,
            dtransformer_label=ENGAGEMENT_BAND_NAMES[dt_level],
            dtransformer_score=dt_score,
            dtransformer_probs=dt_probs,
            attention_component=float(attention_component),
            affect_component=float(affect_component),
            temporal_stability_component=float(temporal_component),
            dominant_emotion=dom_emo,
            intervention_recommended=bool(intervention_recommended),
            reason=reason,
            buffer_frames=len(obs),
            latency_ms=latency_ms,
        )
