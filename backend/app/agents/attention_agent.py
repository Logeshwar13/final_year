"""Module 1: Attention Monitoring Agent (AMA) tailored for ASD learners.

Combines RetinaFace (robust localization across occlusions and profile angles)
with MediaPipe FaceLandmarker (478 3D landmarks including iris centers) to
compute Eye Aspect Ratio (EAR), Perspective-n-Point (PnP) head pose angles,
iris gaze deviation, and a baseline-calibrated Attention Score (0-100).
"""

from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import mediapipe as mp
import numpy as np
import torch
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from retinaface.pre_trained_models import get_model as get_retinaface_model

from app.core.config import AttentionConfig

# MediaPipe 468/478 landmark indices
LEFT_EYE_IDX = (33, 160, 158, 133, 153, 144)
RIGHT_EYE_IDX = (362, 385, 387, 263, 373, 380)
LEFT_IRIS_IDX = (468, 469, 470, 471, 472)
RIGHT_IRIS_IDX = (473, 474, 475, 476, 477)

# Canonical 6 facial points for PnP head pose estimation:
# Nose tip (1), Chin (152), Left eye outer (33), Right eye outer (263),
# Left mouth corner (61), Right mouth corner (291)
PNP_LANDMARK_IDX = (1, 152, 33, 263, 61, 291)
GENERIC_3D_HEAD_MODEL = np.array(
    [
        (0.0, 0.0, 0.0),          # Nose tip
        (0.0, -330.0, -65.0),     # Chin
        (-225.0, 170.0, -135.0),  # Left eye outer corner
        (225.0, 170.0, -135.0),   # Right eye outer corner
        (-150.0, -150.0, -125.0), # Left mouth corner
        (150.0, -150.0, -125.0),  # Right mouth corner
    ],
    dtype=np.float64,
)


@dataclass
class BaselineCalibration:
    """Per-learner neutral/focused baseline for ASD-calibrated attention scoring."""

    ear: float = 0.28
    pitch: float = 0.0
    yaw: float = 0.0
    roll: float = 0.0
    gaze_offset_x: float = 0.0
    gaze_offset_y: float = 0.0
    sample_count: int = 0
    is_calibrated: bool = False

    def to_dict(self) -> Dict[str, float | int | bool]:
        return asdict(self)


@dataclass
class AttentionResult:
    """Structured telemetry emitted by the Attention Monitoring Agent."""

    face_detected: bool
    detector_confidence: float
    bbox: Optional[Tuple[int, int, int, int]]
    landmarks_count: int
    ear: float
    blink_detected: bool
    pitch: float
    yaw: float
    roll: float
    gaze_offset_x: float
    gaze_offset_y: float
    ocular_score: float
    pose_score: float
    attention_score: float
    used_fallback_5pt: bool
    latency_ms: float
    gaze_state: str = "Focused on Screen"
    is_looking_away: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


class AttentionCalibrationSession:
    """Accumulates valid frames during a learner's calm calibration window."""

    def __init__(self, min_samples: int = 15) -> None:
        self.min_samples = min_samples
        self._ears: List[float] = []
        self._pitches: List[float] = []
        self._yaws: List[float] = []
        self._rolls: List[float] = []
        self._gaze_x: List[float] = []
        self._gaze_y: List[float] = []

    def add_observation(self, result: AttentionResult) -> None:
        """Record a valid landmark observation (skipping blink frames)."""
        if not result.face_detected or result.used_fallback_5pt or result.blink_detected:
            return
        self._ears.append(result.ear)
        self._pitches.append(result.pitch)
        self._yaws.append(result.yaw)
        self._rolls.append(result.roll)
        self._gaze_x.append(result.gaze_offset_x)
        self._gaze_y.append(result.gaze_offset_y)

    @property
    def sample_count(self) -> int:
        return len(self._ears)

    @property
    def ready(self) -> bool:
        return self.sample_count >= self.min_samples

    def finalize(self) -> BaselineCalibration:
        """Compute robust median baselines so transient movement doesn't skew."""
        if self.sample_count == 0:
            return BaselineCalibration(is_calibrated=False)

        return BaselineCalibration(
            ear=float(np.median(self._ears)),
            pitch=float(np.median(self._pitches)),
            yaw=float(np.median(self._yaws)),
            roll=float(np.median(self._rolls)),
            gaze_offset_x=float(np.median(self._gaze_x)),
            gaze_offset_y=float(np.median(self._gaze_y)),
            sample_count=self.sample_count,
            is_calibrated=self.ready,
        )


def compute_eye_aspect_ratio(eye_pts: np.ndarray) -> float:
    """Compute Eye Aspect Ratio (EAR) from 6 (x, y) eye contour points."""
    p1, p2, p3, p4, p5, p6 = eye_pts
    vertical_a = float(np.linalg.norm(p2 - p6))
    vertical_b = float(np.linalg.norm(p3 - p5))
    horizontal = float(np.linalg.norm(p1 - p4))
    if horizontal < 1e-6:
        return 0.0
    return (vertical_a + vertical_b) / (2.0 * horizontal)


def _rotation_matrix_to_euler_deg(rot_mat: np.ndarray) -> Tuple[float, float, float]:
    """Convert a 3x3 rotation matrix into (pitch, yaw, roll) in degrees."""
    sy = math.sqrt(rot_mat[0, 0] ** 2 + rot_mat[1, 0] ** 2)
    singular = sy < 1e-6
    if not singular:
        pitch = math.atan2(rot_mat[2, 1], rot_mat[2, 2])
        yaw = math.atan2(-rot_mat[2, 0], sy)
        roll = math.atan2(rot_mat[1, 0], rot_mat[0, 0])
    else:
        pitch = math.atan2(-rot_mat[1, 2], rot_mat[1, 1])
        yaw = math.atan2(-rot_mat[2, 0], sy)
        roll = 0.0
    return (
        float(np.degrees(pitch)),
        float(np.degrees(yaw)),
        float(np.degrees(roll)),
    )


def solve_pnp_head_pose(
    landmarks_px: np.ndarray,
    image_shape: Tuple[int, int],
) -> Tuple[float, float, float]:
    """Estimate head pitch, yaw, and roll using PnP with Levenberg-Marquardt refinement."""
    height, width = image_shape
    image_points = landmarks_px[list(PNP_LANDMARK_IDX), :2].astype(np.float64)

    focal_length = float(max(width, height))
    center = (width / 2.0, height / 2.0)
    camera_matrix = np.array(
        [
            [focal_length, 0.0, center[0]],
            [0.0, focal_length, center[1]],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    dist_coeffs = np.zeros((4, 1), dtype=np.float64)

    success, rvec, tvec = cv2.solvePnP(
        GENERIC_3D_HEAD_MODEL,
        image_points,
        camera_matrix,
        dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    if not success:
        return 0.0, 0.0, 0.0

    if hasattr(cv2, "solvePnPRefineLM"):
        rvec, _ = cv2.solvePnPRefineLM(
            GENERIC_3D_HEAD_MODEL,
            image_points,
            camera_matrix,
            dist_coeffs,
            rvec,
            tvec,
        )

    rot_mat, _ = cv2.Rodrigues(rvec)
    pitch, yaw, roll = _rotation_matrix_to_euler_deg(rot_mat)

    # Normalize pitch around neutral 0 deg (camera-looking pose often flips near +/-180)
    if pitch > 90.0:
        pitch -= 180.0
    elif pitch < -90.0:
        pitch += 180.0
    return pitch, yaw, roll


def estimate_5pt_head_pose(landmarks_5pt: Sequence[Sequence[float]]) -> Tuple[float, float, float]:
    """Fallback coarse yaw/pitch estimate from RetinaFace 5-point landmarks."""
    left_eye, right_eye, nose, left_mouth, right_mouth = [
        np.asarray(pt, dtype=np.float64) for pt in landmarks_5pt
    ]
    eye_mid = 0.5 * (left_eye + right_eye)
    mouth_mid = 0.5 * (left_mouth + right_mouth)
    inter_ocular = max(float(np.linalg.norm(right_eye - left_eye)), 1.0)
    face_height = max(float(np.linalg.norm(mouth_mid - eye_mid)), 1.0)

    # Nose horizontal shift relative to eye midpoint approximates yaw
    yaw_ratio = (nose[0] - eye_mid[0]) / (0.5 * inter_ocular)
    yaw = float(np.clip(yaw_ratio * 30.0, -75.0, 75.0))

    # Nose vertical ratio between eyes and mouth approximates pitch
    vert_ratio = ((nose[1] - eye_mid[1]) / face_height) - 0.55
    pitch = float(np.clip(vert_ratio * 45.0, -60.0, 60.0))

    dy = right_eye[1] - left_eye[1]
    dx = max(right_eye[0] - left_eye[0], 1e-6)
    roll = float(np.degrees(math.atan2(dy, dx)))
    return pitch, yaw, roll


def compute_iris_gaze_offset(landmarks_px: np.ndarray) -> Tuple[float, float]:
    """Compute normalized iris center offset (-1..+1) relative to eye corners."""
    if landmarks_px.shape[0] < 478:
        return 0.0, 0.0

    def _eye_gaze(iris_idx: Tuple[int, ...], outer_idx: int, inner_idx: int, top_idx: int, bot_idx: int) -> Tuple[float, float]:
        iris_center = landmarks_px[iris_idx[0], :2]
        outer = landmarks_px[outer_idx, :2]
        inner = landmarks_px[inner_idx, :2]
        top = landmarks_px[top_idx, :2]
        bot = landmarks_px[bot_idx, :2]
        eye_center = 0.5 * (outer + inner)
        half_w = max(float(np.linalg.norm(inner - outer)) * 0.5, 1.0)
        half_h = max(float(np.linalg.norm(bot - top)) * 0.5, 1.0)
        gx = float((iris_center[0] - eye_center[0]) / half_w)
        gy = float((iris_center[1] - eye_center[1]) / half_h)
        return gx, gy

    lx, ly = _eye_gaze(LEFT_IRIS_IDX, 33, 133, 159, 145)
    rx, ry = _eye_gaze(RIGHT_IRIS_IDX, 362, 263, 386, 374)
    return float(np.clip(0.5 * (lx + rx), -1.0, 1.0)), float(np.clip(0.5 * (ly + ry), -1.0, 1.0))


def classify_gaze_state(
    signed_yaw: float,
    signed_pitch: float,
    rel_gx: float,
    rel_gy: float,
    ocular_score: float,
    pose_score: float,
    yaw_deadzone: float,
    pitch_deadzone: float,
) -> Tuple[str, bool]:
    """Return human-readable gaze state and whether learner is looking away."""
    if ocular_score <= 25.0:
        return "Eyes Closed / Drowsy", True
    if pose_score < 60.0 or abs(signed_yaw) > yaw_deadzone or abs(signed_pitch) > pitch_deadzone:
        if abs(signed_yaw) >= abs(signed_pitch):
            direction = "Right" if signed_yaw > 0 else "Left"
        else:
            direction = "Down" if signed_pitch > 0 else "Up"
        return f"Looking Elsewhere ({direction})", True
    if abs(rel_gx) > 0.42 or abs(rel_gy) > 0.45:
        if abs(rel_gx) >= abs(rel_gy):
            direction = "Right" if rel_gx > 0 else "Left"
        else:
            direction = "Down" if rel_gy > 0 else "Up"
        return f"Looking Elsewhere ({direction})", True
    return "Focused on Screen", False


def calculate_asd_attention_score(
    ear: float,
    pitch: float,
    yaw: float,
    baseline: Optional[BaselineCalibration],
    config: AttentionConfig,
    ui_recently_active: bool = False,
    gaze_offset_x: float = 0.0,
    gaze_offset_y: float = 0.0,
) -> Tuple[float, float, float]:
    """Compute (ocular_score, pose_score, composite_attention_score) with ASD calibration."""
    if baseline and baseline.is_calibrated and baseline.ear > 1e-3:
        ear_ratio = ear / baseline.ear
        if ear_ratio >= config.ear_baseline_ratio_open:
            ocular_score = 100.0
        elif ear_ratio >= config.ear_baseline_ratio_closed:
            span = config.ear_baseline_ratio_open - config.ear_baseline_ratio_closed
            ocular_score = ((ear_ratio - config.ear_baseline_ratio_closed) / span) * 100.0
        else:
            ocular_score = 10.0

        rel_yaw = abs(yaw - baseline.yaw)
        rel_pitch = abs(pitch - baseline.pitch)
        rel_gx = abs(gaze_offset_x - baseline.gaze_offset_x)
        rel_gy = abs(gaze_offset_y - baseline.gaze_offset_y)
    else:
        if ear >= config.ear_open_threshold:
            ocular_score = 100.0
        elif ear >= config.ear_closed_threshold:
            span = config.ear_open_threshold - config.ear_closed_threshold
            ocular_score = ((ear - config.ear_closed_threshold) / span) * 100.0
        else:
            ocular_score = 10.0

        rel_yaw = abs(yaw)
        rel_pitch = abs(pitch)
        rel_gx = abs(gaze_offset_x)
        rel_gy = abs(gaze_offset_y)

    if rel_yaw <= config.asd_yaw_deadzone_deg and rel_pitch <= config.asd_pitch_deadzone_deg:
        pose_score = 100.0
    elif rel_yaw <= config.asd_yaw_max_deg and rel_pitch <= config.asd_pitch_max_deg:
        yaw_penalty = max(rel_yaw - config.asd_yaw_deadzone_deg, 0.0) * 2.5
        pitch_penalty = max(rel_pitch - config.asd_pitch_deadzone_deg, 0.0) * 2.2
        pose_score = max(15.0, 100.0 - yaw_penalty - pitch_penalty)
    else:
        pose_score = 15.0

    # Penalize eye-only gaze shifts away from the screen even when head is still
    if rel_gx > 0.42 or rel_gy > 0.45:
        gaze_penalty = max(rel_gx - 0.42, 0.0) * 55.0 + max(rel_gy - 0.45, 0.0) * 45.0
        pose_score = max(20.0, pose_score - gaze_penalty)

    # Autistic learners may look slightly away while still actively tapping/solving tasks.
    if ui_recently_active and pose_score < 60.0:
        pose_score = 60.0

    composite = (config.ocular_weight * ocular_score) + (config.pose_weight * pose_score)
    composite = float(np.clip(composite, 0.0, 100.0))
    return float(ocular_score), float(pose_score), composite


class AttentionMonitoringAgent:
    """Agent 1: Non-invasive visual attention tracking for ASD learners."""

    def __init__(
        self,
        config: Optional[AttentionConfig] = None,
        device: Optional[str] = None,
        use_retinaface: bool = True,
        always_run_retinaface: bool = False,
    ) -> None:
        self.config = config or AttentionConfig()
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.use_retinaface = use_retinaface
        self.always_run_retinaface = always_run_retinaface

        self._retinaface = None
        if self.use_retinaface:
            self._retinaface = get_retinaface_model(
                self.config.retinaface_model_name,
                max_size=self.config.retinaface_max_size,
                device=self.device,
            )
            self._retinaface.eval()

        model_path = Path(self.config.face_landmarker_path)
        if not model_path.exists():
            raise FileNotFoundError(
                f"MediaPipe FaceLandmarker model not found at {model_path}"
            )

        options = vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=True,
            num_faces=1,
            min_face_detection_confidence=self.config.mp_min_detection_confidence,
            min_face_presence_confidence=self.config.mp_min_presence_confidence,
        )
        self._landmarker = vision.FaceLandmarker.create_from_options(options)

    def close(self) -> None:
        """Release MediaPipe native resources cleanly."""
        if getattr(self, "_landmarker", None) is not None:
            self._landmarker.close()
            self._landmarker = None

    def __enter__(self) -> "AttentionMonitoringAgent":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def _detect_face_retinaface(self, rgb_image: np.ndarray) -> Optional[dict]:
        if self._retinaface is None:
            return None
        with torch.no_grad():
            preds = self._retinaface.predict_jsons(rgb_image)
        valid = [
            p
            for p in preds
            if p.get("bbox") and float(p.get("score", 0.0)) >= self.config.retinaface_score_threshold
        ]
        if not valid:
            return None
        # Choose largest/highest-confidence face
        return max(
            valid,
            key=lambda p: float(p["score"]) * max(1, (p["bbox"][2] - p["bbox"][0]) * (p["bbox"][3] - p["bbox"][1])),
        )

    def _extract_mediapipe_landmarks(
        self,
        rgb_image: np.ndarray,
        rf_pred: Optional[dict],
        run_full_image: bool = True,
    ) -> Optional[np.ndarray]:
        """Run MediaPipe on full image first; fallback to padded RetinaFace crop."""
        h, w = rgb_image.shape[:2]
        if run_full_image:
            res = self._landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_image))
            if res.face_landmarks:
                pts = res.face_landmarks[0]
                return np.array([[lm.x * w, lm.y * h, lm.z * w] for lm in pts], dtype=np.float64)

        if rf_pred is None:
            return None

        x1, y1, x2, y2 = [int(v) for v in rf_pred["bbox"]]
        bw, bh = max(1, x2 - x1), max(1, y2 - y1)
        pad_x, pad_y = int(0.6 * bw), int(0.6 * bh)
        cx1, cy1 = max(0, x1 - pad_x), max(0, y1 - pad_y)
        cx2, cy2 = min(w, x2 + pad_x), min(h, y2 + pad_y)
        crop = rgb_image[cy1:cy2, cx1:cx2]
        if crop.size == 0:
            return None

        ch, cw = crop.shape[:2]
        target_size = 256
        resized = cv2.resize(crop, (target_size, target_size), interpolation=cv2.INTER_CUBIC)
        res_crop = self._landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=resized))
        if not res_crop.face_landmarks:
            return None

        pts = res_crop.face_landmarks[0]
        return np.array(
            [[cx1 + lm.x * cw, cy1 + lm.y * ch, lm.z * cw] for lm in pts],
            dtype=np.float64,
        )

    def process_frame(
        self,
        bgr_frame: np.ndarray,
        baseline: Optional[BaselineCalibration] = None,
        ui_recently_active: bool = False,
    ) -> AttentionResult:
        """Analyze a single ephemeral BGR frame and return ASD-calibrated attention metrics."""
        t0 = time.perf_counter()
        if bgr_frame is None or bgr_frame.size == 0:
            return AttentionResult(
                face_detected=False,
                detector_confidence=0.0,
                bbox=None,
                landmarks_count=0,
                ear=0.0,
                blink_detected=False,
                pitch=0.0,
                yaw=0.0,
                roll=0.0,
                gaze_offset_x=0.0,
                gaze_offset_y=0.0,
                ocular_score=0.0,
                pose_score=0.0,
                attention_score=0.0,
                used_fallback_5pt=False,
                latency_ms=0.0,
            )

        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        rf_pred: Optional[dict] = None
        landmarks_px: Optional[np.ndarray] = None

        if self.always_run_retinaface:
            rf_pred = self._detect_face_retinaface(rgb)
            landmarks_px = self._extract_mediapipe_landmarks(rgb, rf_pred, run_full_image=True)
        else:
            # Fast-path MediaPipe first; invoke RetinaFace only for recovery on misses.
            landmarks_px = self._extract_mediapipe_landmarks(rgb, None, run_full_image=True)
            if landmarks_px is None and self.use_retinaface:
                rf_pred = self._detect_face_retinaface(rgb)
                if rf_pred is not None:
                    landmarks_px = self._extract_mediapipe_landmarks(
                        rgb, rf_pred, run_full_image=False
                    )

        if landmarks_px is not None:
            left_ear = compute_eye_aspect_ratio(landmarks_px[list(LEFT_EYE_IDX), :2])
            right_ear = compute_eye_aspect_ratio(landmarks_px[list(RIGHT_EYE_IDX), :2])
            ear = 0.5 * (left_ear + right_ear)
            blink_threshold = (
                baseline.ear * self.config.ear_baseline_ratio_closed
                if (baseline and baseline.is_calibrated)
                else self.config.ear_closed_threshold
            )
            blink_detected = ear < blink_threshold

            pitch, yaw, roll = solve_pnp_head_pose(landmarks_px, rgb.shape[:2])
            gaze_x, gaze_y = compute_iris_gaze_offset(landmarks_px)
            ocular_score, pose_score, attention_score = calculate_asd_attention_score(
                ear=ear,
                pitch=pitch,
                yaw=yaw,
                baseline=baseline,
                config=self.config,
                ui_recently_active=ui_recently_active,
                gaze_offset_x=gaze_x,
                gaze_offset_y=gaze_y,
            )
            signed_yaw = yaw - (baseline.yaw if (baseline and baseline.is_calibrated) else 0.0)
            signed_pitch = pitch - (baseline.pitch if (baseline and baseline.is_calibrated) else 0.0)
            rel_gx = gaze_x - (baseline.gaze_offset_x if (baseline and baseline.is_calibrated) else 0.0)
            rel_gy = gaze_y - (baseline.gaze_offset_y if (baseline and baseline.is_calibrated) else 0.0)
            gaze_state, is_looking_away = classify_gaze_state(
                signed_yaw=signed_yaw,
                signed_pitch=signed_pitch,
                rel_gx=rel_gx,
                rel_gy=rel_gy,
                ocular_score=ocular_score,
                pose_score=pose_score,
                yaw_deadzone=self.config.asd_yaw_deadzone_deg,
                pitch_deadzone=self.config.asd_pitch_deadzone_deg,
            )

            bbox = (
                tuple(int(v) for v in rf_pred["bbox"])
                if rf_pred is not None
                else (
                    int(np.min(landmarks_px[:, 0])),
                    int(np.min(landmarks_px[:, 1])),
                    int(np.max(landmarks_px[:, 0])),
                    int(np.max(landmarks_px[:, 1])),
                )
            )
            conf = float(rf_pred["score"]) if rf_pred is not None else 0.90
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return AttentionResult(
                face_detected=True,
                detector_confidence=conf,
                bbox=bbox,
                landmarks_count=int(landmarks_px.shape[0]),
                ear=float(ear),
                blink_detected=bool(blink_detected),
                pitch=float(pitch),
                yaw=float(yaw),
                roll=float(roll),
                gaze_offset_x=float(gaze_x),
                gaze_offset_y=float(gaze_y),
                ocular_score=ocular_score,
                pose_score=pose_score,
                attention_score=attention_score,
                used_fallback_5pt=False,
                latency_ms=latency_ms,
                gaze_state=gaze_state,
                is_looking_away=is_looking_away,
            )

        # Fallback: RetinaFace detected extreme profile/occluded face via 5-point landmarks
        if rf_pred is not None and rf_pred.get("landmarks"):
            pitch, yaw, roll = estimate_5pt_head_pose(rf_pred["landmarks"])
            default_ear = baseline.ear if (baseline and baseline.is_calibrated) else 0.25
            ocular_score, pose_score, attention_score = calculate_asd_attention_score(
                ear=default_ear,
                pitch=pitch,
                yaw=yaw,
                baseline=baseline,
                config=self.config,
                ui_recently_active=ui_recently_active,
            )
            # Without 478-pt eye contour visibility, do not claim 100% ocular focus on severe head turns.
            if pose_score < 50.0:
                ocular_score = min(ocular_score, 45.0)
                attention_score = float(
                    np.clip(
                        (self.config.ocular_weight * ocular_score)
                        + (self.config.pose_weight * pose_score),
                        0.0,
                        100.0,
                    )
                )
            signed_yaw = yaw - (baseline.yaw if (baseline and baseline.is_calibrated) else 0.0)
            signed_pitch = pitch - (baseline.pitch if (baseline and baseline.is_calibrated) else 0.0)
            gaze_state, is_looking_away = classify_gaze_state(
                signed_yaw=signed_yaw,
                signed_pitch=signed_pitch,
                rel_gx=0.0,
                rel_gy=0.0,
                ocular_score=ocular_score,
                pose_score=pose_score,
                yaw_deadzone=self.config.asd_yaw_deadzone_deg,
                pitch_deadzone=self.config.asd_pitch_deadzone_deg,
            )
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return AttentionResult(
                face_detected=True,
                detector_confidence=float(rf_pred["score"]),
                bbox=tuple(int(v) for v in rf_pred["bbox"]),
                landmarks_count=5,
                ear=float(default_ear),
                blink_detected=False,
                pitch=float(pitch),
                yaw=float(yaw),
                roll=float(roll),
                gaze_offset_x=0.0,
                gaze_offset_y=0.0,
                ocular_score=ocular_score,
                pose_score=pose_score,
                attention_score=attention_score,
                used_fallback_5pt=True,
                latency_ms=latency_ms,
                gaze_state=gaze_state,
                is_looking_away=is_looking_away,
            )

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return AttentionResult(
            face_detected=False,
            detector_confidence=0.0,
            bbox=None,
            landmarks_count=0,
            ear=0.0,
            blink_detected=False,
            pitch=0.0,
            yaw=0.0,
            roll=0.0,
            gaze_offset_x=0.0,
            gaze_offset_y=0.0,
            ocular_score=0.0,
            pose_score=0.0,
            attention_score=0.0,
            used_fallback_5pt=False,
            latency_ms=latency_ms,
            gaze_state="No Face Detected",
            is_looking_away=True,
        )

