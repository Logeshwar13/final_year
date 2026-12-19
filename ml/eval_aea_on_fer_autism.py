"""Compare Swin-Tiny, FER-ViT, and soft Ensemble on held-out FER-Autism test set."""

from __future__ import annotations

import pathlib
import sys
import time
from typing import Dict, List

import timm
import torch
from PIL import Image
from sklearn.metrics import accuracy_score, classification_report, f1_score
from torchvision import transforms
from transformers import AutoModelForImageClassification

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.agents.emotion_agent import map_raw_to_pedagogical  # noqa: E402

TEST_ROOT = PROJECT_ROOT / "data" / "fer_autism" / "Autism emotion recogition dataset" / "test"
RAW_TO_PED = {
    "Natural": "Neutral",
    "anger": "Frustrated",
    "fear": "Confused",
    "surprise": "Confused",
    "joy": "Happy",
    "sadness": "Bored",
}


@torch.no_grad()
def main() -> None:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    swin_ckpt = torch.load(PROJECT_ROOT / "ml" / "checkpoints" / "asd_emotion_swin.pt", map_location=device, weights_only=True)
    classes: List[str] = list(swin_ckpt["classes"])
    swin = timm.create_model(swin_ckpt["backbone"], pretrained=False, num_classes=len(classes)).to(device).eval()
    swin.load_state_dict(swin_ckpt["model_state_dict"])

    vit_ckpt = torch.load(PROJECT_ROOT / "ml" / "checkpoints" / "asd_emotion_fer_vit.pt", map_location=device, weights_only=True)
    vit = AutoModelForImageClassification.from_pretrained(
        vit_ckpt["pretrained_id"], num_labels=len(classes), ignore_mismatched_sizes=True
    ).to(device).eval()
    vit.load_state_dict(vit_ckpt["model_state_dict"])

    tf_swin = transforms.Compose(
        [transforms.Resize((224, 224)), transforms.ToTensor(), transforms.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225))]
    )
    tf_vit = transforms.Compose(
        [transforms.Resize((224, 224)), transforms.ToTensor(), transforms.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5))]
    )

    y_raw: List[str] = []
    p_swin: List[str] = []
    p_vit: List[str] = []
    p_ens: List[str] = []
    p_ens_ped: List[str] = []

    latencies_ms: List[float] = []
    for cls_name in classes:
        for p in sorted((TEST_ROOT / cls_name).glob("*.jpg")):
            img = Image.open(p).convert("RGB")
            t0 = time.perf_counter()
            x1 = tf_swin(img).unsqueeze(0).to(device)
            x2 = tf_vit(img).unsqueeze(0).to(device)
            prob1 = torch.softmax(swin(x1), dim=1).squeeze(0)
            prob2 = torch.softmax(vit(pixel_values=x2).logits, dim=1).squeeze(0)
            prob_e = 0.5 * prob1 + 0.5 * prob2
            if device.type == "cuda":
                torch.cuda.synchronize()
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            y_raw.append(cls_name)
            p_swin.append(classes[int(prob1.argmax())])
            p_vit.append(classes[int(prob2.argmax())])
            p_ens.append(classes[int(prob_e.argmax())])

            raw_dict: Dict[str, float] = {classes[i]: float(prob_e[i].item()) for i in range(len(classes))}
            ped_dict = map_raw_to_pedagogical(raw_dict)
            p_ens_ped.append(max(ped_dict.items(), key=lambda kv: kv[1])[0])

    print(f"Evaluated {len(y_raw)} held-out test images on {device} (ensemble mean latency={sum(latencies_ms)/len(latencies_ms):.2f} ms/img)")
    print("\n=== 6-Class Raw Emotion Results ===")
    for name, preds in [("Swin-Tiny", p_swin), ("FER-ViT", p_vit), ("Ensemble", p_ens)]:
        print(f"  {name:10s}: acc={accuracy_score(y_raw, preds)*100:.2f}%  macro_f1={f1_score(y_raw, preds, average='macro'):.4f}")

    y_ped = [RAW_TO_PED[y] for y in y_raw]
    print("\n=== 5-Class Pedagogical State Results (Happy, Neutral, Bored, Confused, Frustrated) ===")
    for name, preds in [
        ("Swin-Tiny", [RAW_TO_PED[y] for y in p_swin]),
        ("FER-ViT", [RAW_TO_PED[y] for y in p_vit]),
        ("Ensemble", p_ens_ped),
    ]:
        print(f"  {name:10s}: acc={accuracy_score(y_ped, preds)*100:.2f}%  macro_f1={f1_score(y_ped, preds, average='macro'):.4f}")

    print("\n=== Ensemble 5-Class Pedagogical Report ===")
    print(classification_report(y_ped, p_ens_ped, zero_division=0))


if __name__ == "__main__":
    main()
