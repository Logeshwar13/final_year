"""Train and evaluate an ASD-adapted Swin Transformer emotion classifier on FER-Autism."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import time
from collections import Counter
from typing import Dict, List, Tuple

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedShuffleSplit
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
import timm

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
DATASET_ROOT = PROJECT_ROOT / "data" / "fer_autism" / "Autism emotion recogition dataset"
CHECKPOINT_PATH = PROJECT_ROOT / "ml" / "checkpoints" / "asd_emotion_swin.pt"
METRICS_PATH = PROJECT_ROOT / "ml" / "checkpoints" / "asd_emotion_metrics.json"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def scan_split(split_dir: pathlib.Path, deduplicate: bool = True) -> Tuple[List[Tuple[pathlib.Path, int]], List[str]]:
    classes = sorted(d.name for d in split_dir.iterdir() if d.is_dir())
    class_to_idx = {c: i for i, c in enumerate(classes)}
    seen_hashes = set()
    samples: List[Tuple[pathlib.Path, int]] = []
    skipped_dups = 0

    for cls_name in classes:
        cls_dir = split_dir / cls_name
        for p in sorted(cls_dir.iterdir()):
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
                continue
            if deduplicate:
                digest = hashlib.md5(p.read_bytes()).hexdigest()
                if digest in seen_hashes:
                    skipped_dups += 1
                    continue
                seen_hashes.add(digest)
            samples.append((p, class_to_idx[cls_name]))

    if deduplicate and skipped_dups:
        print(f"Deduplicated {skipped_dups} exact duplicate files in {split_dir.name}")
    return samples, classes


class EmotionImageDataset(Dataset):
    def __init__(self, samples: List[Tuple[pathlib.Path, int]], transform: transforms.Compose) -> None:
        self.samples = samples
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int]:
        path, label = self.samples[idx]
        with Image.open(path) as img:
            img = img.convert("RGB")
            tensor = self.transform(img)
        return tensor, label


def build_transforms(input_size: int = 224) -> Tuple[transforms.Compose, transforms.Compose]:
    mean = (0.485, 0.456, 0.406)
    std = (0.229, 0.224, 0.225)
    train_tf = transforms.Compose(
        [
            transforms.RandomResizedCrop(input_size, scale=(0.8, 1.0)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=12),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.15),
            transforms.ToTensor(),
            transforms.Normalize(mean, std),
        ]
    )
    eval_tf = transforms.Compose(
        [
            transforms.Resize((input_size, input_size)),
            transforms.ToTensor(),
            transforms.Normalize(mean, std),
        ]
    )
    return train_tf, eval_tf


@torch.no_grad()
def evaluate_model(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
) -> Tuple[float, float, List[int], List[int], float]:
    model.eval()
    all_preds: List[int] = []
    all_targets: List[int] = []
    t0 = time.perf_counter()

    for x, y in loader:
        x = x.to(device, non_blocking=True)
        with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
            logits = model(x)
        preds = logits.argmax(dim=1).cpu().tolist()
        all_preds.extend(preds)
        all_targets.extend(y.tolist())

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    per_sample_ms = elapsed_ms / max(1, len(all_targets))
    acc = sum(int(p == t) for p, t in zip(all_preds, all_targets)) / max(1, len(all_targets))
    macro_f1 = float(f1_score(all_targets, all_preds, average="macro"))
    return acc, macro_f1, all_preds, all_targets, per_sample_ms


def main() -> None:
    parser = argparse.ArgumentParser(description="Train ASD Swin-Tiny Emotion Classifier")
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--backbone", type=str, default="swin_tiny_patch4_window7_224")
    args = parser.parse_args()

    set_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training {args.backbone} on device={device}")

    all_train_samples, classes = scan_split(DATASET_ROOT / "train", deduplicate=True)
    test_samples, test_classes = scan_split(DATASET_ROOT / "test", deduplicate=False)
    assert classes == test_classes, f"Class mismatch: {classes} vs {test_classes}"

    labels = [lbl for _, lbl in all_train_samples]
    splitter = StratifiedShuffleSplit(n_splits=1, test_size=0.15, random_state=42)
    train_idx, val_idx = next(splitter.split(np.zeros(len(labels)), labels))
    train_samples = [all_train_samples[i] for i in train_idx]
    val_samples = [all_train_samples[i] for i in val_idx]

    print(
        f"Classes ({len(classes)}): {classes}\n"
        f"Splits -> train={len(train_samples)}, val={len(val_samples)}, test={len(test_samples)}"
    )
    print("Train class counts:", {classes[k]: v for k, v in sorted(Counter(lbl for _, lbl in train_samples).items())})

    train_tf, eval_tf = build_transforms(224)
    train_loader = DataLoader(
        EmotionImageDataset(train_samples, train_tf),
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=0,
        pin_memory=(device.type == "cuda"),
    )
    val_loader = DataLoader(
        EmotionImageDataset(val_samples, eval_tf),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
        pin_memory=(device.type == "cuda"),
    )
    test_loader = DataLoader(
        EmotionImageDataset(test_samples, eval_tf),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
        pin_memory=(device.type == "cuda"),
    )

    model = timm.create_model(args.backbone, pretrained=True, num_classes=len(classes)).to(device)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    best_val_f1 = -1.0
    best_epoch = 0

    for epoch in range(1, args.epochs + 1):
        model.train()
        running_loss = 0.0
        for x, y in train_loader:
            x = x.to(device, non_blocking=True)
            y = y.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                logits = model(x)
                loss = criterion(logits, y)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            running_loss += float(loss.item()) * x.size(0)

        scheduler.step()
        train_loss = running_loss / max(1, len(train_samples))
        val_acc, val_f1, _, _, _ = evaluate_model(model, val_loader, device)
        print(
            f"Epoch {epoch:02d}/{args.epochs} | train_loss={train_loss:.4f} | "
            f"val_acc={val_acc*100:.2f}% | val_macro_f1={val_f1:.4f}"
        )

        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_epoch = epoch
            torch.save(
                {
                    "backbone": args.backbone,
                    "classes": classes,
                    "input_size": 224,
                    "model_state_dict": model.state_dict(),
                    "best_val_acc": val_acc,
                    "best_val_macro_f1": val_f1,
                    "best_epoch": best_epoch,
                },
                CHECKPOINT_PATH,
            )

    # Load best checkpoint and evaluate on official held-out test set
    ckpt = torch.load(CHECKPOINT_PATH, map_location=device, weights_only=True)
    model.load_state_dict(ckpt["model_state_dict"])
    test_acc, test_f1, test_preds, test_targets, ms_per_sample = evaluate_model(model, test_loader, device)
    report: Dict[str, object] = classification_report(
        test_targets, test_preds, target_names=classes, output_dict=True, zero_division=0
    )
    cm = confusion_matrix(test_targets, test_preds).tolist()

    print(f"\n=== Held-Out FER-Autism Test Evaluation (best epoch {best_epoch}) ===")
    print(f"Test Accuracy : {test_acc*100:.2f}%")
    print(f"Test Macro-F1 : {test_f1:.4f}")
    print(f"Batch Latency : {ms_per_sample:.2f} ms/image")
    print(classification_report(test_targets, test_preds, target_names=classes, zero_division=0))

    METRICS_PATH.write_text(
        json.dumps(
            {
                "backbone": args.backbone,
                "classes": classes,
                "best_epoch": best_epoch,
                "best_val_macro_f1": best_val_f1,
                "test_accuracy": test_acc,
                "test_macro_f1": test_f1,
                "test_per_sample_ms": ms_per_sample,
                "confusion_matrix": cm,
                "classification_report": report,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Saved model to {CHECKPOINT_PATH} and metrics to {METRICS_PATH}")


if __name__ == "__main__":
    main()

