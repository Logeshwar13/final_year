"""Fine-tune facial-expression-pretrained ViT (trpakov/vit-face-expression) on FER-Autism."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import time
from typing import Dict, List, Tuple

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedShuffleSplit
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from transformers import AutoModelForImageClassification

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
DATASET_ROOT = PROJECT_ROOT / "data" / "fer_autism" / "Autism emotion recogition dataset"
CHECKPOINT_PATH = PROJECT_ROOT / "ml" / "checkpoints" / "asd_emotion_fer_vit.pt"
METRICS_PATH = PROJECT_ROOT / "ml" / "checkpoints" / "asd_emotion_fer_vit_metrics.json"
PRETRAINED_ID = "trpakov/vit-face-expression"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def scan_split(split_dir: pathlib.Path, deduplicate: bool = True) -> Tuple[List[Tuple[pathlib.Path, int]], List[str]]:
    classes = sorted(d.name for d in split_dir.iterdir() if d.is_dir())
    class_to_idx = {c: i for i, c in enumerate(classes)}
    seen = set()
    samples: List[Tuple[pathlib.Path, int]] = []
    for cls_name in classes:
        for p in sorted((split_dir / cls_name).iterdir()):
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
                continue
            if deduplicate:
                h = hashlib.md5(p.read_bytes()).hexdigest()
                if h in seen:
                    continue
                seen.add(h)
            samples.append((p, class_to_idx[cls_name]))
    return samples, classes


class RandomGaussianNoise:
    """Match noisy/grainy augmentation artifacts present in ASD FER benchmarks."""

    def __init__(self, p: float = 0.35, std_range: Tuple[float, float] = (0.03, 0.14)) -> None:
        self.p = p
        self.std_range = std_range

    def __call__(self, tensor: torch.Tensor) -> torch.Tensor:
        if random.random() < self.p:
            std = random.uniform(*self.std_range)
            tensor = (tensor + torch.randn_like(tensor) * std).clamp(-1.0, 1.0)
        return tensor


class EmotionDataset(Dataset):
    def __init__(self, samples: List[Tuple[pathlib.Path, int]], tf: transforms.Compose) -> None:
        self.samples = samples
        self.tf = tf

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int]:
        path, label = self.samples[idx]
        with Image.open(path) as img:
            return self.tf(img.convert("RGB")), label


@torch.no_grad()
def evaluate(model: nn.Module, loader: DataLoader, device: torch.device) -> Tuple[float, float, List[int], List[int], float]:
    model.eval()
    preds, targets = [], []
    t0 = time.perf_counter()
    for x, y in loader:
        x = x.to(device, non_blocking=True)
        with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
            logits = model(pixel_values=x).logits
        preds.extend(logits.argmax(dim=1).cpu().tolist())
        targets.extend(y.tolist())
    ms = ((time.perf_counter() - t0) * 1000.0) / max(1, len(targets))
    acc = sum(int(p == t) for p, t in zip(preds, targets)) / max(1, len(targets))
    f1 = float(f1_score(targets, preds, average="macro"))
    return acc, f1, preds, targets, ms


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=4e-5)
    args = parser.parse_args()

    set_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    all_train, classes = scan_split(DATASET_ROOT / "train", deduplicate=True)
    test_samples, _ = scan_split(DATASET_ROOT / "test", deduplicate=False)
    labels = [lbl for _, lbl in all_train]
    splitter = StratifiedShuffleSplit(n_splits=1, test_size=0.15, random_state=42)
    tr_idx, va_idx = next(splitter.split(np.zeros(len(labels)), labels))
    train_samples = [all_train[i] for i in tr_idx]
    val_samples = [all_train[i] for i in va_idx]

    # trpakov/vit-face-expression uses mean=0.5, std=0.5 at 224x224
    train_tf = transforms.Compose(
        [
            transforms.RandomResizedCrop(224, scale=(0.75, 1.0)),
            transforms.RandomHorizontalFlip(0.5),
            transforms.RandomRotation(15),
            transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.2),
            transforms.ToTensor(),
            transforms.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5)),
            RandomGaussianNoise(p=0.35),
        ]
    )
    eval_tf = transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5)),
        ]
    )

    train_loader = DataLoader(EmotionDataset(train_samples, train_tf), batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(EmotionDataset(val_samples, eval_tf), batch_size=args.batch_size, shuffle=False)
    test_loader = DataLoader(EmotionDataset(test_samples, eval_tf), batch_size=args.batch_size, shuffle=False)

    model = AutoModelForImageClassification.from_pretrained(
        PRETRAINED_ID,
        num_labels=len(classes),
        ignore_mismatched_sizes=True,
    ).to(device)

    # Slightly higher LR for the new 6-class classifier head than the ViT backbone
    head_params = list(model.classifier.parameters())
    head_ids = {id(p) for p in head_params}
    backbone_params = [p for p in model.parameters() if id(p) not in head_ids]
    optimizer = torch.optim.AdamW(
        [{"params": backbone_params, "lr": args.lr}, {"params": head_params, "lr": args.lr * 5.0}],
        weight_decay=1e-2,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    best_f1 = -1.0
    best_epoch = 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        total_loss = 0.0
        for x, y in train_loader:
            x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                logits = model(pixel_values=x).logits
                loss = criterion(logits, y)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            total_loss += float(loss.item()) * x.size(0)
        scheduler.step()

        val_acc, val_f1, _, _, _ = evaluate(model, val_loader, device)
        print(f"Epoch {epoch:02d}/{args.epochs} | loss={total_loss/len(train_samples):.4f} | val_acc={val_acc*100:.2f}% | val_f1={val_f1:.4f}")
        if val_f1 > best_f1:
            best_f1 = val_f1
            best_epoch = epoch
            torch.save(
                {
                    "model_type": "hf_vit",
                    "pretrained_id": PRETRAINED_ID,
                    "classes": classes,
                    "input_size": 224,
                    "mean": [0.5, 0.5, 0.5],
                    "std": [0.5, 0.5, 0.5],
                    "model_state_dict": model.state_dict(),
                    "best_val_acc": val_acc,
                    "best_val_macro_f1": val_f1,
                    "best_epoch": best_epoch,
                },
                CHECKPOINT_PATH,
            )

    ckpt = torch.load(CHECKPOINT_PATH, map_location=device, weights_only=True)
    model.load_state_dict(ckpt["model_state_dict"])
    test_acc, test_f1, preds, targets, ms = evaluate(model, test_loader, device)
    print(f"\n=== FER-Pretrained ViT Fine-Tuned on FER-Autism Test (epoch {best_epoch}) ===")
    print(f"Test Accuracy: {test_acc*100:.2f}% | Test Macro-F1: {test_f1:.4f} | {ms:.2f} ms/img")
    print(classification_report(targets, preds, target_names=classes, zero_division=0))

    METRICS_PATH.write_text(
        json.dumps(
            {
                "pretrained_id": PRETRAINED_ID,
                "classes": classes,
                "best_epoch": best_epoch,
                "best_val_macro_f1": best_f1,
                "test_accuracy": test_acc,
                "test_macro_f1": test_f1,
                "test_per_sample_ms": ms,
                "confusion_matrix": confusion_matrix(targets, preds).tolist(),
                "classification_report": classification_report(targets, preds, target_names=classes, output_dict=True, zero_division=0),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
