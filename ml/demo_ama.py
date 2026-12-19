"""Interactive visual demo for Step 2 (Attention Monitoring Agent + ASD Calibration).

Supports two modes:
1. Real dataset images (`--source fadc`): runs AMA on FADC ASD images and saves
   annotated preview frames + a summary contact sheet in `data/previews/`.
2. Live laptop webcam (`--source webcam`): opens a live OpenCV preview window
   showing face detection, EAR, head pose, and raw vs. calibrated Attention Score.
"""

from __future__ import annotations

import argparse
import pathlib
import sys
import time
from typing import Optional

import cv2
import numpy as np

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.agents.attention_agent import (  # noqa: E402
    AttentionCalibrationSession,
    AttentionMonitoringAgent,
    AttentionResult,
    BaselineCalibration,
)


def annotate_frame(
    frame: np.ndarray,
    res: AttentionResult,
    baseline: Optional[BaselineCalibration],
    label: str = "",
) -> np.ndarray:
    """Draw bounding box and AMA telemetry onto a copy of the BGR frame."""
    canvas = frame.copy()
    h, w = canvas.shape[:2]

    # Upscale small 224x224 dataset images so text overlay is crisp and readable
    if w < 480:
        scale = 480.0 / w
        canvas = cv2.resize(canvas, (480, int(h * scale)), interpolation=cv2.INTER_CUBIC)
    else:
        scale = 1.0

    if res.face_detected and res.bbox is not None:
        x1, y1, x2, y2 = [int(v * scale) for v in res.bbox]
        color = (0, 200, 100) if res.attention_score >= 60 else (0, 165, 255)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)

    score_color = (0, 220, 120) if res.attention_score >= 60 else (0, 140, 255)
    mode = "5pt-Fallback" if res.used_fallback_5pt else f"{res.landmarks_count}pt-Mesh"
    cal_tag = "CAL:ON" if (baseline and baseline.is_calibrated) else "CAL:OFF"

    lines = [
        f"{label} [{mode}] ({cal_tag})" if label else f"[{mode}] ({cal_tag})",
        f"Attention: {res.attention_score:.1f}/100  ({res.latency_ms:.1f} ms)",
        f"EAR: {res.ear:.3f}  Yaw: {res.yaw:+.1f}  Pitch: {res.pitch:+.1f}",
    ]
    if not res.face_detected:
        lines = [f"{label} [NO FACE DETECTED]".strip(), "Attention: 0.0/100"]

    cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 78), (20, 24, 30), -1)
    for idx, text in enumerate(lines):
        y = 22 + idx * 22
        col = score_color if idx == 1 else (235, 240, 245)
        cv2.putText(canvas, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.56, col, 1, cv2.LINE_AA)

    return canvas


def run_fadc_preview(limit: int, show_window: bool) -> None:
    asd_dir = PROJECT_ROOT / "data" / "fadc" / "FADC DATASET" / "ASD"
    out_dir = PROJECT_ROOT / "data" / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)

    paths = sorted(asd_dir.glob("*.jpg"))[:limit]
    if not paths:
        print(f"No FADC images found in {asd_dir}")
        return

    with AttentionMonitoringAgent() as agent:
        # Calibrate on first 15 images as a sample baseline, then score all images
        cal_session = AttentionCalibrationSession(min_samples=min(10, len(paths)))
        for p in paths:
            res = agent.process_frame(cv2.imread(str(p)))
            cal_session.add_observation(res)
        baseline = cal_session.finalize()

        annotated = []
        for idx, p in enumerate(paths):
            img = cv2.imread(str(p))
            raw_res = agent.process_frame(img, baseline=None)
            cal_res = agent.process_frame(img, baseline=baseline)
            print(
                f"[{idx+1}/{len(paths)}] {p.name}: "
                f"detected={cal_res.face_detected} landmarks={cal_res.landmarks_count} "
                f"EAR={cal_res.ear:.3f} yaw={cal_res.yaw:+.1f} pitch={cal_res.pitch:+.1f} "
                f"raw_score={raw_res.attention_score:.1f} -> cal_score={cal_res.attention_score:.1f} "
                f"({cal_res.latency_ms:.1f} ms)"
            )
            card = annotate_frame(img, cal_res, baseline, label=f"ASD/{p.name}")
            cv2.imwrite(str(out_dir / f"preview_{p.stem}.jpg"), card)
            annotated.append(card)

    # Build a 2-column contact sheet
    cols = 2
    rows = (len(annotated) + cols - 1) // cols
    cell_h, cell_w = annotated[0].shape[:2]
    grid = np.zeros((rows * cell_h, cols * cell_w, 3), dtype=np.uint8)
    for i, card in enumerate(annotated):
        r, c = divmod(i, cols)
        grid[r * cell_h : (r + 1) * cell_h, c * cell_w : (c + 1) * cell_w] = card

    grid_path = out_dir / "fadc_ama_contact_sheet.jpg"
    cv2.imwrite(str(grid_path), grid)
    print(f"\nSaved annotated contact sheet to: {grid_path}")

    if show_window:
        cv2.imshow("FocusLearn AMA - FADC ASD Preview (Press any key)", grid)
        cv2.waitKey(0)
        cv2.destroyAllWindows()


def run_webcam(camera_index: int) -> None:
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        print(f"Could not open webcam index {camera_index}.")
        return

    baseline: Optional[BaselineCalibration] = None
    cal_session: Optional[AttentionCalibrationSession] = None
    ui_active = False

    print("Webcam Demo Controls:")
    print("  [C] Start 20-frame ASD personal baseline calibration")
    print("  [R] Reset calibration")
    print("  [U] Toggle UI-active cushion (simulates active clicking/tapping)")
    print("  [Q] Quit")

    with AttentionMonitoringAgent() as agent:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            res = agent.process_frame(frame, baseline=baseline, ui_recently_active=ui_active)
            status = "LIVE"
            if cal_session is not None:
                cal_session.add_observation(res)
                status = f"CALIBRATING {cal_session.sample_count}/{cal_session.min_samples}"
                if cal_session.ready:
                    baseline = cal_session.finalize()
                    cal_session = None
                    print(f"Calibration complete: {baseline.to_dict()}")

            if ui_active:
                status += " | UI_ACTIVE"

            card = annotate_frame(frame, res, baseline, label=status)
            cv2.putText(
                card,
                "Keys: [C] Calibrate  [R] Reset  [U] UI-Active  [Q] Quit",
                (10, card.shape[0] - 12),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (200, 210, 220),
                1,
                cv2.LINE_AA,
            )
            cv2.imshow("FocusLearn Step 2 - Live AMA Demo", card)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                break
            elif key in (ord("c"), ord("C")):
                cal_session = AttentionCalibrationSession(min_samples=20)
                print("Started 20-frame baseline calibration—look comfortably at the screen...")
            elif key in (ord("r"), ord("R")):
                baseline = None
                cal_session = None
                print("Baseline calibration reset.")
            elif key in (ord("u"), ord("U")):
                ui_active = not ui_active
                print(f"UI-active cushion: {ui_active}")

    cap.release()
    cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactive AMA demo")
    parser.add_argument("--source", choices=["fadc", "webcam"], default="fadc")
    parser.add_argument("--limit", type=int, default=6, help="Number of FADC images to preview")
    parser.add_argument("--camera", type=int, default=0, help="Webcam device index")
    parser.add_argument("--show", action="store_true", help="Display OpenCV window for FADC preview")
    args = parser.parse_args()

    if args.source == "fadc":
        run_fadc_preview(limit=args.limit, show_window=args.show)
    else:
        run_webcam(camera_index=args.camera)


if __name__ == "__main__":
    main()

