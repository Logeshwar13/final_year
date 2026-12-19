"""Central configuration for the FocusLearn ASD Adaptive Learning Platform."""

from pathlib import Path
from dataclasses import dataclass


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CHECKPOINTS_DIR = PROJECT_ROOT / "ml" / "checkpoints"
DATA_DIR = PROJECT_ROOT / "data"


@dataclass(frozen=True)
class AttentionConfig:
    """Configuration for the Attention Monitoring Agent (AMA)."""

    face_landmarker_path: Path = CHECKPOINTS_DIR / "face_landmarker.task"
    retinaface_model_name: str = "resnet50_2020-07-20"
    retinaface_max_size: int = 640
    retinaface_score_threshold: float = 0.65
    mp_min_detection_confidence: float = 0.25
    mp_min_presence_confidence: float = 0.25

    # Ocular / EAR parameters (Algorithm 2 + ASD baseline normalization)
    ear_open_threshold: float = 0.24
    ear_closed_threshold: float = 0.17
    ear_baseline_ratio_open: float = 0.85
    ear_baseline_ratio_closed: float = 0.60

    # ASD-friendly head pose deadzones (degrees relative to personal baseline)
    asd_yaw_deadzone_deg: float = 22.0
    asd_pitch_deadzone_deg: float = 20.0
    asd_yaw_max_deg: float = 40.0
    asd_pitch_max_deg: float = 35.0

    # Composite attention weights (from Report Algorithm 2)
    ocular_weight: float = 0.55
    pose_weight: float = 0.45

    # Calibration window (30s @ 24 FPS or min valid frames)
    calibration_min_samples: int = 15


@dataclass(frozen=True)
class EmotionConfig:
    """Configuration for the ASD-adapted Emotion Analysis Agent (AEA)."""

    swin_checkpoint_path: Path = CHECKPOINTS_DIR / "asd_emotion_swin.pt"
    vit_checkpoint_path: Path = CHECKPOINTS_DIR / "asd_emotion_fer_vit.pt"
    backbone_name: str = "swin_tiny_patch4_window7_224"
    default_mode: str = "vit"  # "vit" (fast) | "ensemble" | "swin"
    input_size: int = 224
    # 3-second temporal smoothing window at 24 FPS (Report Section 1.6 & Algorithm 1)
    smoothing_window_frames: int = 72
    pedagogical_states: tuple[str, ...] = (
        "Happy",
        "Neutral",
        "Bored",
        "Confused",
        "Frustrated",
    )


@dataclass(frozen=True)
class EngagementConfig:
    """Configuration for the Engagement Assessment Agent (EAA)."""

    dtransformer_checkpoint_path: Path = CHECKPOINTS_DIR / "dtransformer_asd.pt"
    # 3.0s sliding buffer @ 24 FPS; evaluated every 1.5s (36 frames) per Report Section 3.3.1
    buffer_window_frames: int = 72
    eval_stride_frames: int = 36
    tube_sample_frames: int = 8
    frame_size: int = 112

    # Fusion weights for ASD-adapted Engagement Score (0-100)
    attention_weight: float = 0.45
    affect_weight: float = 0.40
    temporal_weight: float = 0.15

    # Engagement thresholds (Report Algorithm 1 & Section 3.3.1)
    low_threshold: float = 50.0
    high_threshold: float = 75.0
    recovery_threshold: float = 60.0


@dataclass(frozen=True)
class InterventionConfig:
    """Configuration for the Intervention Decision Agent (IDA) & ASD safety guards."""

    trigger_engagement_threshold: float = 50.0
    recovery_engagement_threshold: float = 60.0
    cooldown_seconds: float = 12.0
    # Require 1 evaluation for acute distress/frustration, configurable for mild drops
    max_consecutive_unresolved: int = 2




