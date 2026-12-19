"""Benchmark the complete Step 2-4 pipeline (AMA -> AEA -> EAA) across real ASD scenarios."""

from __future__ import annotations

import pathlib
import statistics
import sys
from typing import List, Tuple

import cv2

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.agents.attention_agent import AttentionCalibrationSession, AttentionMonitoringAgent  # noqa: E402
from app.agents.emotion_agent import EmotionAnalysisAgent  # noqa: E402
from app.agents.engagement_agent import EngagementAssessmentAgent  # noqa: E402

FER_TEST = PROJECT_ROOT / "data" / "fer_autism" / "Autism emotion recogition dataset" / "test"
FADC_ASD = PROJECT_ROOT / "data" / "fadc" / "FADC DATASET" / "ASD"


def run_scenario(
    name: str,
    image_paths: List[pathlib.Path],
    ama: AttentionMonitoringAgent,
    aea: EmotionAnalysisAgent,
    eaa: EngagementAssessmentAgent,
    ui_active: bool,
    use_calibration: bool = False,
) -> None:
    aea.reset_smoother()
    eaa.reset()

    baseline = None
    if use_calibration:
        cal = AttentionCalibrationSession(min_samples=min(8, len(image_paths)))
        for p in image_paths:
            cal.add_observation(ama.process_frame(cv2.imread(str(p))))
        baseline = cal.finalize()

    frame_latencies: List[float] = []
    for p in image_paths:
        frame = cv2.imread(str(p))
        att = ama.process_frame(frame, baseline=baseline, ui_recently_active=ui_active)
        emo = aea.classify_frame(frame, bbox=att.bbox, use_smoothing=True)
        eaa.push_frame(frame, att, emo, ui_recently_active=ui_active)
        frame_latencies.append(att.latency_ms + emo.latency_ms)

    eng = eaa.assess()
    print(f"\n=== Scenario: {name} ({len(image_paths)} real ASD frames) ===")
    print(
        f"  Engagement Score : {eng.engagement_score:.1f}/100 [{eng.engagement_band}] "
        f"| Intervention={eng.intervention_recommended}"
    )
    print(
        f"  Components       : Attention={eng.attention_component:.1f}, "
        f"Affect={eng.affect_component:.1f}, DTransformer={eng.temporal_stability_component:.1f} "
        f"({eng.dtransformer_label})"
    )
    print(f"  Dominant Emotion : {eng.dominant_emotion} | Reason: {eng.reason}")
    print(
        f"  Latency          : AMA+AEA mean={statistics.mean(frame_latencies):.1f} ms/frame | "
        f"EAA tube eval={eng.latency_ms:.1f} ms"
    )


def main() -> None:
    scenarios: List[Tuple[str, List[pathlib.Path], bool, bool]] = [
        ("Engaged Positive ASD Flow (FER-Autism/joy)", sorted((FER_TEST / "joy").glob("*.jpg"))[:12], True, False),
        ("Calm Neutral ASD Baseline (FER-Autism/Natural)", sorted((FER_TEST / "Natural").glob("*.jpg"))[:12], True, False),
        ("Cognitive Confusion / Overload (FER-Autism/fear)", sorted((FER_TEST / "fear").glob("*.jpg"))[:12], False, False),
        ("Frustration / Distress (FER-Autism/anger)", sorted((FER_TEST / "anger").glob("*.jpg"))[:12], False, False),
        ("ASD Natural Sideways Posture + Calibration + UI-Active (FADC/ASD)", sorted(FADC_ASD.glob("*.jpg"))[:16], True, True),
    ]

    aea = EmotionAnalysisAgent(mode="ensemble")
    eaa = EngagementAssessmentAgent()
    print(f"EAA loaded trained DTransformer weights: {eaa.has_trained_weights} (device={eaa.device})")

    with AttentionMonitoringAgent() as ama:
        # Warmup
        w_img = cv2.imread(str(scenarios[0][1][0]))
        w_att = ama.process_frame(w_img)
        w_emo = aea.classify_frame(w_img, bbox=w_att.bbox, use_smoothing=False)
        eaa.push_frame(w_img, w_att, w_emo)
        _ = eaa.assess()

        for title, paths, ui_active, use_cal in scenarios:
            run_scenario(title, paths, ama, aea, eaa, ui_active=ui_active, use_calibration=use_cal)


if __name__ == "__main__":
    main()
