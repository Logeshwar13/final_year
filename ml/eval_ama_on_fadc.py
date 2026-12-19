"""Evaluate Attention Monitoring Agent (AMA) on real ASD and TD images from FADC-Dataset."""

from __future__ import annotations

import argparse
import pathlib
import statistics
import sys

import cv2

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.agents.attention_agent import (  # noqa: E402
    AttentionCalibrationSession,
    AttentionMonitoringAgent,
)


def evaluate_split(agent: AttentionMonitoringAgent, folder: pathlib.Path, limit: int) -> None:
    paths = sorted(folder.glob("*.jpg"))[:limit]
    if not paths:
        print(f"No images found in {folder}")
        return

    cal_session = AttentionCalibrationSession(min_samples=15)
    results = []
    for p in paths:
        res = agent.process_frame(cv2.imread(str(p)))
        results.append(res)
        cal_session.add_observation(res)

    baseline = cal_session.finalize()
    detected = [r for r in results if r.face_detected]
    full_mesh = [r for r in detected if not r.used_fallback_5pt]
    fallback_5pt = [r for r in detected if r.used_fallback_5pt]

    calibrated_scores = [
        agent.process_frame(cv2.imread(str(p)), baseline=baseline).attention_score
        for p in paths[: min(30, len(paths))]
    ]

    latencies = [r.latency_ms for r in results]
    lat_sorted = sorted(latencies)
    p95 = lat_sorted[int(0.95 * (len(lat_sorted) - 1))]

    print(f"\n=== Split: {folder.name} ({len(paths)} real images) ===")
    print(f"Face Detected (RetinaFace/MP): {len(detected)}/{len(paths)} ({100*len(detected)/len(paths):.1f}%)")
    print(f"  - Full 478-pt MediaPipe Mesh : {len(full_mesh)}/{len(paths)}")
    print(f"  - RetinaFace 5-pt Fallback   : {len(fallback_5pt)}/{len(paths)}")
    if full_mesh:
        print(
            f"Mean EAR: {statistics.mean(r.ear for r in full_mesh):.3f} | "
            f"Mean |Yaw|: {statistics.mean(abs(r.yaw) for r in full_mesh):.1f} deg | "
            f"Mean |Pitch|: {statistics.mean(abs(r.pitch) for r in full_mesh):.1f} deg"
        )
    if detected:
        print(
            f"Raw Attention Score (0-100)  : mean={statistics.mean(r.attention_score for r in detected):.1f}, "
            f"median={statistics.median(r.attention_score for r in detected):.1f}"
        )
    print(
        f"Group Baseline Calibration   : calibrated={baseline.is_calibrated}, "
        f"median_EAR={baseline.ear:.3f}, median_yaw={baseline.yaw:.1f} deg, "
        f"calibrated_mean_score={statistics.mean(calibrated_scores):.1f}"
    )
    print(
        f"Inference Latency            : mean={statistics.mean(latencies):.1f} ms "
        f"({1000.0 / max(statistics.mean(latencies), 1e-3):.1f} FPS), p95={p95:.1f} ms"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100, help="Images per split (ASD / TD)")
    args = parser.parse_args()

    fadc_root = PROJECT_ROOT / "data" / "fadc" / "FADC DATASET"
    with AttentionMonitoringAgent() as agent:
        print(f"Running AMA benchmark on device={agent.device}")
        warmup_img = cv2.imread(str(next((fadc_root / "ASD").glob("*.jpg"))))
        _ = agent.process_frame(warmup_img)
        if agent._retinaface is not None:
            _ = agent._detect_face_retinaface(cv2.cvtColor(warmup_img, cv2.COLOR_BGR2RGB))
        evaluate_split(agent, fadc_root / "ASD", args.limit)
        evaluate_split(agent, fadc_root / "TD", args.limit)


if __name__ == "__main__":
    main()

