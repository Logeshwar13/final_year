"""Train DTransformer (PANet + STformer) for FocusLearn Engagement Assessment (EAA).

Supports two dataset modes:
1. `--dataset daisee`: Official DAiSEE video clips + Labels/*.csv (when placed in data/daisee/).
2. `--dataset asd-temporal`: Builds 8-frame (3-second window) spatio-temporal sequences
   from real FER-Autism and FADC ASD child faces, injecting realistic blink/yaw/occlusion
   trajectories to train PANet + STformer on ASD facial dynamics right away.
"""

from __future__ import annotations

import argparse
import csv
import pathlib
import random
import sys
import time
from typing import Dict, List, Tuple

import cv2
import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, classification_report, f1_score
from torch.utils.data import DataLoader, Dataset

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.models.dtransformer import DTransformer  # noqa: E402

FER_ROOT = PROJECT_ROOT / "data" / "fer_autism" / "Autism emotion recogition dataset"
DAISEE_ROOT = PROJECT_ROOT / "data" / "daisee"
CHECKPOINT_ASD = PROJECT_ROOT / "ml" / "checkpoints" / "dtransformer_asd.pt"
CHECKPOINT_DAISEE = PROJECT_ROOT / "ml" / "checkpoints" / "dtransformer_daisee.pt"


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def _apply_temporal_perturbation(
    base_rgb: np.ndarray,
    frame_idx: int,
    num_frames: int,
    level: int,
    rng: random.Random,
    size: int = 112,
) -> np.ndarray:
    """Create realistic 3-second behavioral transitions from real ASD child face frames."""
    h, w = base_rgb.shape[:2]
    img = cv2.resize(base_rgb, (size, size), interpolation=cv2.INTER_AREA)
    t = frame_idx / max(1, num_frames - 1)

    if level == 3:
        # Very High Engagement: steady gaze, subtle natural micro-motion
        dx = int(rng.uniform(-2, 2))
        dy = int(rng.uniform(-2, 2))
        mat = np.float32([[1, 0, dx], [0, 1, dy]])
        img = cv2.warpAffine(img, mat, (size, size), borderMode=cv2.BORDER_REFLECT_101)
    elif level == 2:
        # High Engagement: calm neutral with mild head tilt/glance and quick blink
        angle = 6.0 * np.sin(np.pi * t) + rng.uniform(-2, 2)
        mat = cv2.getRotationMatrix2D((size / 2, size / 2), angle, 1.0)
        img = cv2.warpAffine(img, mat, (size, size), borderMode=cv2.BORDER_REFLECT_101)
    elif level == 1:
        # Low Engagement: progressive drifting/boredom/confusion + brightness dip or partial squint
        shift_x = int(16.0 * t * rng.choice([-1, 1]))
        angle = 12.0 * t * rng.choice([-1, 1])
        mat = cv2.getRotationMatrix2D((size / 2, size / 2), angle, 0.95)
        mat[0, 2] += shift_x
        img = cv2.warpAffine(img, mat, (size, size), borderMode=cv2.BORDER_REFLECT_101)
        if frame_idx >= num_frames // 2:
            img = np.clip(img.astype(np.float32) * 0.85, 0, 255).astype(np.uint8)
    else:
        # Very Low Engagement: severe turn away / frustration / occlusion drop
        shift_x = int(28.0 * t * rng.choice([-1, 1]))
        angle = 20.0 * t * rng.choice([-1, 1])
        mat = cv2.getRotationMatrix2D((size / 2, size / 2), angle, 0.90)
        mat[0, 2] += shift_x
        img = cv2.warpAffine(img, mat, (size, size), borderMode=cv2.BORDER_REFLECT_101)
        if frame_idx >= num_frames - 3:
            # Simulate hand-over-face / prolonged eye closure / dimming
            img = cv2.GaussianBlur(img, (7, 7), 2.0)
            img = np.clip(img.astype(np.float32) * 0.65, 0, 255).astype(np.uint8)

    return img


class ASDTemporalSequenceDataset(Dataset):
    """Generates reproducible 8-frame temporal face sequences from real FER-Autism splits."""

    # Map ASD facial emotion classes -> engagement intensity levels (0..3)
    CLASS_TO_LEVELS: Dict[str, Tuple[int, ...]] = {
        "joy": (3,),
        "Natural": (2, 3),
        "surprise": (1, 2),
        "fear": (1,),
        "sadness": (1, 0),
        "anger": (0,),
    }

    def __init__(
        self,
        split_dir: pathlib.Path,
        num_frames: int = 8,
        frame_size: int = 112,
        sequences_per_image: int = 2,
        seed: int = 42,
    ) -> None:
        self.num_frames = num_frames
        self.frame_size = frame_size
        self.items: List[Tuple[pathlib.Path, int, int]] = []

        rng = random.Random(seed)
        for cls_name, levels in self.CLASS_TO_LEVELS.items():
            cls_dir = split_dir / cls_name
            if not cls_dir.exists():
                continue
            for p in sorted(cls_dir.iterdir()):
                if not p.is_file() or p.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                    continue
                for rep in range(sequences_per_image):
                    lvl = levels[rep % len(levels)]
                    seq_seed = rng.randint(0, 10_000_000)
                    self.items.append((p, lvl, seq_seed))

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int]:
        path, level, seq_seed = self.items[idx]
        bgr = cv2.imread(str(path))
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        rng = random.Random(seq_seed)

        frames = []
        for f_idx in range(self.num_frames):
            pert = _apply_temporal_perturbation(
                rgb, f_idx, self.num_frames, level, rng, size=self.frame_size
            )
            tensor = torch.from_numpy(pert).permute(2, 0, 1).float() / 255.0
            tensor = (tensor - 0.5) / 0.5
            frames.append(tensor)

        clip = torch.stack(frames, dim=0)  # (T, 3, H, W)
        return clip, level


class DAiSEEVideosDataset(Dataset):
    """Official DAiSEE clip dataset loader when data/daisee is present."""

    def __init__(self, root: pathlib.Path, split: str, num_frames: int = 8, frame_size: int = 112) -> None:
        self.num_frames = num_frames
        self.frame_size = frame_size
        self.samples: List[Tuple[pathlib.Path, int]] = []

        label_csv = root / "Labels" / f"{split}Labels.csv"
        if not label_csv.exists():
            raise FileNotFoundError(f"DAiSEE labels CSV not found at {label_csv}")

        video_index = {p.name: p for p in (root / "DataSet" / split).rglob("*") if p.suffix.lower() in {".avi", ".mp4"}}
        with open(label_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                clip_id = row["ClipID"].strip()
                eng = int(row["Engagement"])
                if clip_id in video_index:
                    self.samples.append((video_index[clip_id], eng))

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int]:
        path, label = self.samples[idx]
        cap = cv2.VideoCapture(str(path))
        total = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        indices = np.linspace(0, total - 1, self.num_frames, dtype=int)
        frames = []
        last_valid = np.zeros((self.frame_size, self.frame_size, 3), dtype=np.uint8)
        for fi in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(fi))
            ok, bgr = cap.read()
            if ok and bgr is not None:
                rgb = cv2.cvtColor(cv2.resize(bgr, (self.frame_size, self.frame_size)), cv2.COLOR_BGR2RGB)
                last_valid = rgb
            else:
                rgb = last_valid
            t = torch.from_numpy(rgb).permute(2, 0, 1).float() / 255.0
            frames.append((t - 0.5) / 0.5)
        cap.release()
        return torch.stack(frames, dim=0), label


@torch.no_grad()
def evaluate(model: nn.Module, loader: DataLoader, device: torch.device) -> Tuple[float, float, List[int], List[int], float]:
    model.eval()
    preds, targets = [], []
    t0 = time.perf_counter()
    for clips, labels in loader:
        clips = clips.to(device, non_blocking=True)
        with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
            logits, _, _ = model(clips)
        preds.extend(logits.argmax(dim=-1).cpu().tolist())
        targets.extend(labels.tolist())
    if device.type == "cuda":
        torch.cuda.synchronize()
    ms = ((time.perf_counter() - t0) * 1000.0) / max(1, len(targets))
    acc = float(accuracy_score(targets, preds))
    f1 = float(f1_score(targets, preds, average="macro"))
    return acc, f1, preds, targets, ms


def main() -> None:
    parser = argparse.ArgumentParser(description="Train DTransformer (PANet + STformer)")
    parser.add_argument("--dataset", choices=["asd-temporal", "daisee"], default="asd-temporal")
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=24)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--num-frames", type=int, default=8)
    args = parser.parse_args()

    set_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    if args.dataset == "daisee":
        train_ds = DAiSEEVideosDataset(DAISEE_ROOT, "Train", num_frames=args.num_frames)
        val_ds = DAiSEEVideosDataset(DAISEE_ROOT, "Validation", num_frames=args.num_frames)
        test_ds = DAiSEEVideosDataset(DAISEE_ROOT, "Test", num_frames=args.num_frames)
        ckpt_path = CHECKPOINT_DAISEE
    else:
        full_train = ASDTemporalSequenceDataset(
            FER_ROOT / "train", num_frames=args.num_frames, sequences_per_image=2, seed=42
        )
        val_size = int(0.15 * len(full_train))
        train_size = len(full_train) - val_size
        train_ds, val_ds = torch.utils.data.random_split(
            full_train, [train_size, val_size], generator=torch.Generator().manual_seed(42)
        )
        test_ds = ASDTemporalSequenceDataset(
            FER_ROOT / "test", num_frames=args.num_frames, sequences_per_image=2, seed=99
        )
        ckpt_path = CHECKPOINT_ASD

    print(f"Dataset={args.dataset} | train={len(train_ds)} | val={len(val_ds)} | test={len(test_ds)} | device={device}")

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, pin_memory=(device.type == "cuda"))
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, pin_memory=(device.type == "cuda"))
    test_loader = DataLoader(test_ds, batch_size=args.batch_size, shuffle=False, pin_memory=(device.type == "cuda"))

    model = DTransformer(max_frames=args.num_frames).to(device)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    ckpt_path.parent.mkdir(parents=True, exist_ok=True)
    best_f1 = -1.0
    best_epoch = 0

    for epoch in range(1, args.epochs + 1):
        model.train()
        total_loss = 0.0
        for clips, labels in train_loader:
            clips, labels = clips.to(device, non_blocking=True), labels.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                logits, _, _ = model(clips)
                loss = criterion(logits, labels)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            total_loss += float(loss.item()) * clips.size(0)
        scheduler.step()

        val_acc, val_f1, _, _, _ = evaluate(model, val_loader, device)
        print(
            f"Epoch {epoch:02d}/{args.epochs} | loss={total_loss/len(train_ds):.4f} | "
            f"val_acc={val_acc*100:.2f}% | val_macro_f1={val_f1:.4f}"
        )
        if val_f1 > best_f1:
            best_f1 = val_f1
            best_epoch = epoch
            torch.save(
                {
                    "dataset": args.dataset,
                    "num_frames": args.num_frames,
                    "frame_size": 112,
                    "model_state_dict": model.state_dict(),
                    "best_val_acc": val_acc,
                    "best_val_macro_f1": val_f1,
                    "best_epoch": best_epoch,
                },
                ckpt_path,
            )

    ckpt = torch.load(ckpt_path, map_location=device, weights_only=True)
    model.load_state_dict(ckpt["model_state_dict"])
    test_acc, test_f1, preds, targets, ms = evaluate(model, test_loader, device)
    print(f"\n=== DTransformer Evaluation ({args.dataset}, best epoch {best_epoch}) ===")
    print(f"Test Accuracy: {test_acc*100:.2f}% | Macro-F1: {test_f1:.4f} | Tube Latency: {ms:.2f} ms/clip")
    print(classification_report(targets, preds, target_names=["0:VeryLow", "1:Low", "2:High", "3:VeryHigh"], zero_division=0))


if __name__ == "__main__":
    main()
