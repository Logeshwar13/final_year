"""Module 4: Intervention Decision Agent (IDA) tailored for ASD learners.

Implements closed-loop pedagogical decision-making (Report Section 3.2.3 & Algorithm 3)
with ASD-specific sensory safeguards:
- State-matched micro-interventions:
  * Frustrated  -> CALMING_PAUSE (soft encouragement + guided breathing bubble)
  * Confused    -> SIMPLIFIED_VISUAL_EXPLANATION (PECS-style high-contrast step cards)
  * Bored       -> INTERACTIVE_ANIMATION (character-led visual story + audio toggle)
  * Low Attention + Neutral -> EDUCATIONAL_MINI_GAME (calm shape/pattern matching)
  * Manual Request -> SENSORY_BREAK (always honored immediately)
- Cooldown / hysteresis guard so transitions stay predictable and never overwhelm.
- Recovery tracking: verifies Engagement > 60 after intervention or flags teacher alert.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from app.agents.engagement_agent import EngagementResult
from app.core.config import InterventionConfig


@dataclass
class InterventionPayload:
    """Actionable micro-intervention instruction dispatched to the React portal."""

    intervention_id: str
    intervention_type: str  # NONE | CALMING_PAUSE | SIMPLIFIED_VISUAL_EXPLANATION | INTERACTIVE_ANIMATION | EDUCATIONAL_MINI_GAME | SENSORY_BREAK
    triggered: bool
    title: str
    message: str
    trigger_reason: str
    target_duration_sec: int
    sensory_profile: str
    content: Dict[str, Any] = field(default_factory=dict)
    fallback_flag: bool = False
    teacher_alert: bool = False
    cooldown_remaining_sec: float = 0.0
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class InterventionRecord:
    """Logged intervention event and post-intervention recovery outcome."""

    intervention_id: str
    intervention_type: str
    triggered_at: float
    trigger_emotion: str
    trigger_engagement: float
    status: str  # ACTIVE | RESOLVED | ESCALATED
    recovery_engagement: Optional[float] = None
    resolved_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


LESSON_INTERVENTION_CONTENT: Dict[str, Dict[str, Any]] = {
    "shapes": {
        "topic": "Shapes & Visual Patterns",
        "visual_cards": [
            {"step": 1, "title": "Look at the Sides", "caption": "A Triangle has 3 straight sides.", "symbol": "triangle", "color": "#4f46e5"},
            {"step": 2, "title": "Count the Corners", "caption": "A Square has 4 equal sides and 4 corners.", "symbol": "square", "color": "#0d9488"},
            {"step": 3, "title": "No Straight Sides", "caption": "A Circle is completely round with 0 corners.", "symbol": "circle", "color": "#d97706"},
        ],
        "animation": {
            "character": "Leo the Owl",
            "script": [
                "Hi friend! Let's spot shapes together, nice and slow.",
                "Look around your room—your screen is a rectangle, and a clock is a circle!",
                "Tap Next whenever you are ready to continue.",
            ],
        },
        "mini_game": {
            "game_kind": "shape_match",
            "prompt": "Tap all the Circles calmly — no timer, take your time!",
            "target": "circle",
        },
    },
    "counting": {
        "topic": "Calm Counting (1 to 5)",
        "visual_cards": [
            {"step": 1, "title": "One Group", "caption": "Count one apple at a time from left to right.", "symbol": "apple_1", "color": "#059669"},
            {"step": 2, "title": "Touch & Count", "caption": "Point softly: 1... 2... 3 apples.", "symbol": "apple_3", "color": "#0284c7"},
            {"step": 3, "title": "Total Number", "caption": "The last number you say tells how many there are!", "symbol": "apple_5", "color": "#7c3aed"},
        ],
        "animation": {
            "character": "Milo the Turtle",
            "script": [
                "Let's count gentle stepping stones across the pond.",
                "One... two... three... four! You're doing great.",
                "Take a calm breath and tap Continue when ready.",
            ],
        },
        "mini_game": {
            "game_kind": "color_sort",
            "prompt": "Match the calm blue & green stars into the basket.",
            "target": "star",
        },
    },
}


class InterventionDecisionAgent:
    """Agent 4: Hybrid deterministic + ASD-safe state-matched intervention selector."""

    def __init__(self, config: Optional[InterventionConfig] = None) -> None:
        self.config = config or InterventionConfig()
        self._active_intervention: Optional[InterventionRecord] = None
        self._last_completed_ts: float = 0.0
        self._unresolved_streak: int = 0
        self._counter: int = 0
        self.history: List[InterventionRecord] = []

    def reset(self) -> None:
        self._active_intervention = None
        self._last_completed_ts = 0.0
        self._unresolved_streak = 0
        self._counter = 0
        self.history.clear()

    @property
    def active_intervention(self) -> Optional[InterventionRecord]:
        return self._active_intervention

    def _next_id(self) -> str:
        self._counter += 1
        return f"intv-{self._counter:04d}"

    def _lesson_bundle(self, lesson_id: str) -> Dict[str, Any]:
        return LESSON_INTERVENTION_CONTENT.get(lesson_id, LESSON_INTERVENTION_CONTENT["shapes"])

    def _build_payload(
        self,
        intervention_id: str,
        intervention_type: str,
        reason: str,
        lesson_id: str,
        fallback_flag: bool = False,
        teacher_alert: bool = False,
        latency_ms: float = 0.0,
    ) -> InterventionPayload:
        bundle = self._lesson_bundle(lesson_id)

        if intervention_type == "CALMING_PAUSE":
            return InterventionPayload(
                intervention_id=intervention_id,
                intervention_type="CALMING_PAUSE",
                triggered=True,
                title="Calm Breathing Break",
                message="You are doing your best. Let's pause for a gentle breath together.",
                trigger_reason=reason,
                target_duration_sec=120,
                sensory_profile="dimmed_low_stimulus",
                content={
                    "breathing_cycle_sec": 8,
                    "avatar": "Calm Companion",
                    "praise": "It's completely okay to pause when something feels hard.",
                },
                fallback_flag=fallback_flag,
                teacher_alert=teacher_alert,
                latency_ms=latency_ms,
            )

        if intervention_type == "SENSORY_BREAK":
            return InterventionPayload(
                intervention_id=intervention_id,
                intervention_type="SENSORY_BREAK",
                triggered=True,
                title="Quiet Sensory Break",
                message="Take all the quiet time you need. Tap Resume whenever you feel ready.",
                trigger_reason=reason,
                target_duration_sec=90,
                sensory_profile="dimmed_low_stimulus",
                content={
                    "breathing_cycle_sec": 8,
                    "avatar": "Calm Companion",
                    "praise": "Good job asking for a break!",
                },
                fallback_flag=fallback_flag,
                teacher_alert=teacher_alert,
                latency_ms=latency_ms,
            )

        if intervention_type == "SIMPLIFIED_VISUAL_EXPLANATION":
            return InterventionPayload(
                intervention_id=intervention_id,
                intervention_type="SIMPLIFIED_VISUAL_EXPLANATION",
                triggered=True,
                title=f"Step-by-Step Visual Guide: {bundle['topic']}",
                message="Let's look at this one simple picture step at a time.",
                trigger_reason=reason,
                target_duration_sec=60,
                sensory_profile="high_contrast_minimal_text",
                content={"cards": bundle["visual_cards"], "linguistic_complexity": "MINIMAL"},
                fallback_flag=fallback_flag,
                teacher_alert=teacher_alert,
                latency_ms=latency_ms,
            )

        if intervention_type == "INTERACTIVE_ANIMATION":
            return InterventionPayload(
                intervention_id=intervention_id,
                intervention_type="INTERACTIVE_ANIMATION",
                triggered=True,
                title=f"Visual Story: {bundle['topic']}",
                message="Let's watch a short, calm story about this idea.",
                trigger_reason=reason,
                target_duration_sec=45,
                sensory_profile="soft_motion_optional_audio",
                content=bundle["animation"],
                fallback_flag=fallback_flag,
                teacher_alert=teacher_alert,
                latency_ms=latency_ms,
            )

        if intervention_type == "EDUCATIONAL_MINI_GAME":
            return InterventionPayload(
                intervention_id=intervention_id,
                intervention_type="EDUCATIONAL_MINI_GAME",
                triggered=True,
                title="Calm Pattern Mini-Game",
                message="Let's play a quick, quiet matching game to wake up our focus.",
                trigger_reason=reason,
                target_duration_sec=40,
                sensory_profile="predictable_no_timer",
                content=bundle["mini_game"],
                fallback_flag=fallback_flag,
                teacher_alert=teacher_alert,
                latency_ms=latency_ms,
            )

        return InterventionPayload(
            intervention_id="none",
            intervention_type="NONE",
            triggered=False,
            title="Lesson Flow Normal",
            message="Learner is engaged—continuing lesson smoothly.",
            trigger_reason=reason,
            target_duration_sec=0,
            sensory_profile="standard_calm",
            latency_ms=latency_ms,
        )

    def request_manual_break(self, current_engagement: float, lesson_id: str = "shapes") -> InterventionPayload:
        """Always honor a learner's self-advocacy 'I need a break' request."""
        t0 = time.perf_counter()
        intv_id = self._next_id()
        rec = InterventionRecord(
            intervention_id=intv_id,
            intervention_type="SENSORY_BREAK",
            triggered_at=time.time(),
            trigger_emotion="SelfRequested",
            trigger_engagement=current_engagement,
            status="ACTIVE",
        )
        self._active_intervention = rec
        self.history.append(rec)
        return self._build_payload(
            intervention_id=intv_id,
            intervention_type="SENSORY_BREAK",
            reason="Learner requested a sensory break",
            lesson_id=lesson_id,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )

    def complete_active_intervention(self, current_engagement: float) -> Optional[InterventionRecord]:
        """Mark active intervention finished and record whether engagement recovered."""
        if self._active_intervention is None:
            return None
        rec = self._active_intervention
        rec.recovery_engagement = current_engagement
        rec.resolved_at = time.time()
        if current_engagement >= self.config.recovery_engagement_threshold:
            rec.status = "RESOLVED"
            self._unresolved_streak = 0
        else:
            rec.status = "ESCALATED"
            self._unresolved_streak += 1
        self._last_completed_ts = time.time()
        self._active_intervention = None
        return rec

    def evaluate(
        self,
        engagement: EngagementResult,
        lesson_id: str = "shapes",
        now_ts: Optional[float] = None,
        bypass_cooldown: bool = False,
    ) -> InterventionPayload:
        """Select a state-matched micro-intervention or track active recovery."""
        t0 = time.perf_counter()
        now = time.time() if now_ts is None else now_ts

        # If an intervention is currently active, check whether the learner recovered
        if self._active_intervention is not None:
            if engagement.engagement_score >= self.config.recovery_engagement_threshold:
                self.complete_active_intervention(engagement.engagement_score)
                return InterventionPayload(
                    intervention_id="resolved",
                    intervention_type="NONE",
                    triggered=False,
                    title="Engagement Recovered",
                    message="Welcome back! Resuming lesson smoothly.",
                    trigger_reason="Post-intervention engagement recovered above 60",
                    target_duration_sec=0,
                    sensory_profile="standard_calm",
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                )
            return self._build_payload(
                intervention_id=self._active_intervention.intervention_id,
                intervention_type=self._active_intervention.intervention_type,
                reason="Active intervention in progress",
                lesson_id=lesson_id,
                fallback_flag=(self._unresolved_streak >= 1),
                teacher_alert=(self._unresolved_streak >= self.config.max_consecutive_unresolved),
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        should_trigger = (
            engagement.intervention_recommended
            or engagement.engagement_score < self.config.trigger_engagement_threshold
            or engagement.dominant_emotion in {"Bored", "Confused", "Frustrated"}
        )

        if not should_trigger:
            self._unresolved_streak = 0
            return self._build_payload(
                intervention_id="none",
                intervention_type="NONE",
                reason=engagement.reason,
                lesson_id=lesson_id,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        # ASD cooldown guard (bypassable only for acute Frustration or explicit sample demo)
        elapsed_since_last = now - self._last_completed_ts
        if (
            not bypass_cooldown
            and self._last_completed_ts > 0
            and elapsed_since_last < self.config.cooldown_seconds
            and engagement.dominant_emotion != "Frustrated"
        ):
            rem = self.config.cooldown_seconds - elapsed_since_last
            return InterventionPayload(
                intervention_id="cooldown",
                intervention_type="NONE",
                triggered=False,
                title="Sensory Cooldown Active",
                message="Monitoring gently before introducing another prompt.",
                trigger_reason=engagement.reason,
                target_duration_sec=0,
                sensory_profile="standard_calm",
                cooldown_remaining_sec=round(rem, 1),
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        # Algorithm 3: State-matched micro-intervention mapping
        emo = engagement.dominant_emotion
        if emo == "Frustrated":
            intv_type = "CALMING_PAUSE"
        elif emo == "Confused":
            intv_type = "SIMPLIFIED_VISUAL_EXPLANATION"
        elif emo == "Bored":
            intv_type = "INTERACTIVE_ANIMATION"
        else:
            intv_type = "EDUCATIONAL_MINI_GAME"

        intv_id = self._next_id()
        rec = InterventionRecord(
            intervention_id=intv_id,
            intervention_type=intv_type,
            triggered_at=now,
            trigger_emotion=emo,
            trigger_engagement=engagement.engagement_score,
            status="ACTIVE",
        )
        self._active_intervention = rec
        self.history.append(rec)

        return self._build_payload(
            intervention_id=intv_id,
            intervention_type=intv_type,
            reason=engagement.reason,
            lesson_id=lesson_id,
            fallback_flag=(self._unresolved_streak >= 1),
            teacher_alert=(self._unresolved_streak >= self.config.max_consecutive_unresolved),
            latency_ms=(time.perf_counter() - t0) * 1000.0,
        )
