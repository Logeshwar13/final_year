"""Closed-loop 4-Agent Orchestrator unifying AMA -> AEA -> EAA -> IDA.

Manages ephemeral frame ingestion (never writing raw images/video to disk),
personal ASD baseline calibration, session telemetry aggregation, and
Teacher/Parent dashboard snapshots.
"""

from __future__ import annotations

import time
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional

import numpy as np

from app.agents.attention_agent import (
    AttentionCalibrationSession,
    AttentionMonitoringAgent,
    AttentionResult,
    BaselineCalibration,
)
from app.agents.emotion_agent import EmotionAnalysisAgent, EmotionResult
from app.agents.engagement_agent import EngagementAssessmentAgent, EngagementResult
from app.agents.intervention_agent import InterventionDecisionAgent, InterventionPayload
from app.agents import llm_helper
from app.db import supabase_store


@dataclass
class TelemetryPoint:
    timestamp: float
    attention_score: float
    engagement_score: float
    engagement_band: str
    emotion: str
    intervention_type: str


class FocusLearnOrchestrator:
    """Coordinates all 4 FocusLearn autonomous agents for an active learner session."""

    def __init__(
        self,
        student_id: str = "asd-learner-01",
        student_name: str = "Aarav (ASD Demo)",
        emotion_mode: str = "ensemble",
    ) -> None:
        self.student_id = student_id
        self.student_name = student_name
        self.lesson_id = "shapes"

        self.ama = AttentionMonitoringAgent()
        self.aea = EmotionAnalysisAgent(mode=emotion_mode)
        self.eaa = EngagementAssessmentAgent()
        self.ida = InterventionDecisionAgent()

        self.baseline: Optional[BaselineCalibration] = None
        self._cal_session: Optional[AttentionCalibrationSession] = None
        self.telemetry_history: Deque[TelemetryPoint] = deque(maxlen=200)
        self.emotion_counts: Counter[str] = Counter()
        self.last_engagement: Optional[EngagementResult] = None
        self.last_attention: Optional[AttentionResult] = None
        self.last_emotion: Optional[EmotionResult] = None
        self.last_intervention: Optional[InterventionPayload] = None
        self.session_started_at: float = time.time()

    def close(self) -> None:
        self.ama.close()

    def reset_session(self, student_name: Optional[str] = None, lesson_id: Optional[str] = None) -> None:
        if student_name:
            self.student_name = student_name
        if lesson_id:
            self.lesson_id = lesson_id
        self.aea.reset_smoother()
        self.eaa.reset()
        self.ida.reset()
        self.baseline = None
        self._cal_session = None
        self.telemetry_history.clear()
        self.emotion_counts.clear()
        self.last_attention = None
        self.last_emotion = None
        self.last_engagement = None
        self.last_intervention = None
        self.session_started_at = time.time()

    def set_emotion_mode(self, mode: str) -> None:
        if mode != self.aea.mode:
            self.aea = EmotionAnalysisAgent(mode=mode)

    def start_calibration(self, min_samples: int = 12) -> None:
        self._cal_session = AttentionCalibrationSession(min_samples=min_samples)

    def calibrate_frame(self, bgr_frame: np.ndarray) -> Dict[str, Any]:
        if self._cal_session is None:
            self.start_calibration(min_samples=12)
        att = self.ama.process_frame(bgr_frame)
        self._cal_session.add_observation(att)
        if self._cal_session.ready:
            self.baseline = self._cal_session.finalize()
            self._cal_session = None
            return {
                "status": "calibrated",
                "sample_count": self.baseline.sample_count,
                "min_samples": self.baseline.sample_count,
                "baseline": self.baseline.to_dict(),
            }
        return {
            "status": "calibrating",
            "sample_count": self._cal_session.sample_count,
            "min_samples": self._cal_session.min_samples,
            "baseline": self.baseline.to_dict() if self.baseline else None,
        }

    def calibrate_instant_from_frame(self, bgr_frame: np.ndarray) -> Dict[str, Any]:
        """Single-frame quick calibration helper for curated image demo testing."""
        att = self.ama.process_frame(bgr_frame)
        if not att.face_detected:
            return {"status": "no_face", "baseline": None}
        self.baseline = BaselineCalibration(
            ear=max(att.ear, 0.20),
            pitch=att.pitch,
            yaw=att.yaw,
            roll=att.roll,
            gaze_offset_x=att.gaze_offset_x,
            gaze_offset_y=att.gaze_offset_y,
            sample_count=15,
            is_calibrated=True,
        )
        self._cal_session = None
        return {"status": "calibrated", "baseline": self.baseline.to_dict()}

    def clear_calibration(self) -> None:
        self.baseline = None
        self._cal_session = None

    def process_frame(
        self,
        bgr_frame: np.ndarray,
        ui_recently_active: bool = False,
        lesson_id: Optional[str] = None,
        repeat_for_window: int = 1,
        reset_before_sample: bool = False,
        bypass_cooldown: bool = False,
    ) -> Dict[str, Any]:
        """Run full 4-agent closed-loop pipeline on an ephemeral BGR frame."""
        t0 = time.perf_counter()
        active_lesson = lesson_id or self.lesson_id
        self.lesson_id = active_lesson

        if reset_before_sample:
            self.aea.reset_smoother()
            self.eaa.reset()
            self.ida._active_intervention = None
            self.ida._last_completed_ts = 0.0

        att = self.ama.process_frame(
            bgr_frame,
            baseline=self.baseline,
            ui_recently_active=ui_recently_active,
        )

        # For single-image sample testing, repeat push cleanly fills the 3s smoother + EAA tube
        reps = max(1, min(16, int(repeat_for_window)))
        emo: Optional[EmotionResult] = None
        for _ in range(reps):
            emo = self.aea.classify_frame(
                bgr_frame,
                bbox=att.bbox,
                use_smoothing=(reps > 1 or self.aea.smoother.count > 0 or True),
            )
            self.eaa.push_frame(bgr_frame, att, emo, ui_recently_active=ui_recently_active)

        assert emo is not None
        eng = self.eaa.assess()
        intv = self.ida.evaluate(
            eng,
            lesson_id=active_lesson,
            bypass_cooldown=bypass_cooldown,
        )

        self.last_attention = att
        self.last_emotion = emo
        self.last_engagement = eng
        self.last_intervention = intv
        self.emotion_counts[emo.pedagogical_state] += 1

        self.telemetry_history.append(
            TelemetryPoint(
                timestamp=time.time(),
                attention_score=round(att.attention_score, 1),
                engagement_score=round(eng.engagement_score, 1),
                engagement_band=eng.engagement_band,
                emotion=emo.pedagogical_state,
                intervention_type=intv.intervention_type,
            )
        )

        total_ms = (time.perf_counter() - t0) * 1000.0
        supabase_store.log_telemetry(
            student_code=self.student_id,
            attention_score=att.attention_score,
            ocular_score=att.ocular_score,
            pose_score=att.pose_score,
            gaze_state=att.gaze_state,
            is_looking_away=att.is_looking_away,
            ear=att.ear,
            pitch=att.pitch,
            yaw=att.yaw,
            emotion_state=emo.pedagogical_state,
            emotion_confidence=emo.confidence,
            engagement_score=eng.engagement_score,
            engagement_band=eng.engagement_band,
            latency_ms=total_ms,
        )
        if intv.triggered:
            supabase_store.log_intervention(
                student_code=self.student_id,
                intervention_code=intv.intervention_id,
                intervention_type=intv.intervention_type,
                trigger_emotion=emo.pedagogical_state,
                trigger_engagement=eng.engagement_score,
                status="ACTIVE",
            )
        return {
            "student_id": self.student_id,
            "student_name": self.student_name,
            "lesson_id": active_lesson,
            "emotion_mode": self.aea.mode,
            "is_calibrated": bool(self.baseline and self.baseline.is_calibrated),
            "baseline": self.baseline.to_dict() if self.baseline else None,
            "ui_recently_active": ui_recently_active,
            "attention": att.to_dict(),
            "emotion": emo.to_dict(),
            "engagement": eng.to_dict(),
            "intervention": intv.to_dict(),
            "pipeline_latency_ms": round(total_ms, 2),
        }

    def get_teacher_snapshot(self) -> Dict[str, Any]:
        """Return real-time Educator Dashboard payload."""
        att = self.last_attention
        eng = self.last_engagement
        emo = self.last_emotion
        intv = self.last_intervention

        if att is None:
            card_color = "green"
            status_label = "Waiting for Sensor"
        elif intv and intv.triggered:
            card_color = "red"
            status_label = f"Intervention Active ({intv.intervention_type})"
        elif eng and eng.engagement_band == "Low":
            card_color = "amber"
            status_label = "Mild / Emerging Disengagement"
        else:
            card_color = "green"
            status_label = "Focused & Calm"

        live_student = {
            "student_id": self.student_id,
            "student_name": self.student_name,
            "lesson_id": self.lesson_id,
            "card_color": card_color,
            "status_label": status_label,
            "attention_score": round(att.attention_score, 1) if att else 0.0,
            "engagement_score": round(eng.engagement_score, 1) if eng else 0.0,
            "engagement_band": eng.engagement_band if eng else "Pending",
            "dominant_emotion": emo.pedagogical_state if emo else "Neutral",
            "gaze_state": att.gaze_state if att else "Sensor Idle",
            "is_looking_away": bool(att.is_looking_away) if att else False,
            "is_calibrated": bool(self.baseline and self.baseline.is_calibrated),
            "active_intervention": intv.intervention_type if (intv and intv.triggered) else None,
            "teacher_alert": bool(intv and intv.teacher_alert),
        }

        alerts = [
            {
                "id": rec.intervention_id,
                "student_name": self.student_name,
                "type": rec.intervention_type,
                "trigger_emotion": rec.trigger_emotion,
                "trigger_engagement": round(rec.trigger_engagement, 1),
                "status": rec.status,
                "timestamp": rec.triggered_at,
            }
            for rec in reversed(self.ida.history[-10:])
        ]

        return {
            "active_students": [live_student] if att is not None else [],
            "recent_interventions": alerts,
            "telemetry_series": [
                {
                    "idx": idx + 1,
                    "attention": p.attention_score,
                    "engagement": p.engagement_score,
                    "emotion": p.emotion,
                }
                for idx, p in enumerate(list(self.telemetry_history)[-30:])
            ],
        }

    def get_parent_summary(self) -> Dict[str, Any]:
        """Return non-technical Parent Portal digest & IEP progress metrics."""
        history = list(self.telemetry_history)
        total_frames = len(history)
        avg_att = round(sum(p.attention_score for p in history) / total_frames, 1) if total_frames else 0.0
        avg_eng = round(sum(p.engagement_score for p in history) / total_frames, 1) if total_frames else 0.0

        total_intv = len(self.ida.history)
        resolved_intv = sum(1 for r in self.ida.history if r.status == "RESOLVED")
        recovery_rate = round((resolved_intv / total_intv) * 100.0, 1) if total_intv else 100.0

        total_emo = sum(self.emotion_counts.values()) or 1
        emotion_distribution = {
            state: round((self.emotion_counts.get(state, 0) / total_emo) * 100.0, 1)
            for state in ("Happy", "Neutral", "Confused", "Bored", "Frustrated")
        }

        recommendations: List[str] = []
        if emotion_distribution["Confused"] > 20:
            recommendations.append("Use step-by-step pictorial cards (PECS style) before introducing new concepts.")
        if emotion_distribution["Frustrated"] > 15:
            recommendations.append("Schedule a 2-minute quiet breathing pause every 12–15 minutes of screen time.")
        if self.baseline and self.baseline.is_calibrated:
            recommendations.append(
                f"Personal ASD posture baseline calibrated (natural yaw {self.baseline.yaw:+.1f} deg respected)."
            )
        if not recommendations:
            recommendations.append("Great steady focus! Continue short 15-minute visual learning blocks with positive praise.")

        llm_recs = llm_helper.generate_iep_recommendations(
            student_name=self.student_name,
            avg_attention=avg_att,
            avg_engagement=avg_eng,
            dominant_emotions=str(emotion_distribution),
        )
        if llm_recs:
            recommendations = llm_recs

        return {
            "student_id": self.student_id,
            "student_name": self.student_name,
            "session_duration_sec": round(time.time() - self.session_started_at, 1),
            "frames_analyzed": total_frames,
            "avg_attention_score": avg_att,
            "avg_engagement_score": avg_eng,
            "interventions_triggered": total_intv,
            "interventions_resolved": resolved_intv,
            "recovery_rate_pct": recovery_rate,
            "emotion_distribution_pct": emotion_distribution,
            "recommendations": recommendations,
            "intervention_log": [r.to_dict() for r in self.ida.history[-15:]],
        }
