"""FastAPI application exposing the FocusLearn 4-Agent ASD Adaptive Learning API."""

from __future__ import annotations

import asyncio
import base64
import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.agents.intervention_agent import LESSON_INTERVENTION_CONTENT
from app.agents.orchestrator import FocusLearnOrchestrator
from app.db import supabase_store

SAMPLE_DATA_DIR = Path(__file__).resolve().parent / "sample_data"
SAMPLE_VIDEOS_DIR = Path(__file__).resolve().parent / "sample_videos"

LESSONS: List[Dict[str, Any]] = [
    {
        "id": "shapes",
        "title": "Shapes & Visual Patterns",
        "subtitle": "Calm visual geometry for ASD learners",
        "steps": [
            {"heading": "1. Meet the Triangle", "body": "A triangle has 3 straight sides and 3 corners.", "shape": "triangle"},
            {"heading": "2. Meet the Square", "body": "A square has 4 equal sides that match.", "shape": "square"},
            {"heading": "3. Meet the Circle", "body": "A circle is smooth and round all the way around.", "shape": "circle"},
        ],
        "question": {
            "prompt": "Which shape has 3 straight sides?",
            "options": ["Circle", "Triangle", "Square"],
            "answer": "Triangle",
        },
        "intervention_preview": LESSON_INTERVENTION_CONTENT["shapes"],
    },
    {
        "id": "counting",
        "title": "Calm Counting (1 to 5)",
        "subtitle": "One-step-at-a-time counting practice",
        "steps": [
            {"heading": "1. Point and Count", "body": "Count each object gently from left to right.", "shape": "apple_1"},
            {"heading": "2. Grouping by Three", "body": "1, 2, 3 calm green apples sit together.", "shape": "apple_3"},
            {"heading": "3. Knowing the Total", "body": "The last number you say is the total count.", "shape": "apple_5"},
        ],
        "question": {
            "prompt": "If you count 1, 2, 3 apples, how many apples are there?",
            "options": ["2", "3", "5"],
            "answer": "3",
        },
        "intervention_preview": LESSON_INTERVENTION_CONTENT["counting"],
    },
]


class SessionStartRequest(BaseModel):
    student_name: Optional[str] = "Aarav (ASD Demo)"
    lesson_id: Optional[str] = "shapes"
    emotion_mode: Optional[str] = "vit"


class LoginRequest(BaseModel):
    email: str
    password: str


class SignupRequest(BaseModel):
    full_name: str
    email: str
    password: str
    role: str = "student"
    student_id: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    email: str
    full_name: str
    age: Optional[str] = None
    dob: Optional[str] = None
    sensory_mode: Optional[str] = "calm"
    alert_threshold: Optional[str] = "50"


class AnalyzeFrameRequest(BaseModel):
    image_base64: Optional[str] = None
    sample_id: Optional[str] = None
    lesson_id: Optional[str] = "shapes"
    ui_recently_active: bool = False
    emotion_mode: Optional[str] = None
    repeat_for_window: int = 1
    reset_before_sample: bool = False
    bypass_cooldown: bool = False


class CalibrateRequest(BaseModel):
    image_base64: Optional[str] = None
    sample_id: Optional[str] = None
    instant: bool = False


class CompleteInterventionRequest(BaseModel):
    recovered_score: Optional[float] = None


class ScheduleCreateRequest(BaseModel):
    title: str
    target_student_id: str = "all"  # "all" or specific student_id
    scheduled_for: str
    ends_at: Optional[str] = ""
    meeting_type: str = "Live Class"
    notes: Optional[str] = ""


def _decode_base64_bgr(data_url: str) -> np.ndarray:
    payload = data_url.split(",", 1)[1] if "," in data_url else data_url
    raw = base64.b64decode(payload)
    arr = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not decode image payload")
    return img


def _load_sample_bgr(sample_id: str) -> np.ndarray:
    manifest_path = SAMPLE_DATA_DIR / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError("Sample manifest not found")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entry = next((item for item in manifest if item["id"] == sample_id), None)
    if entry is None:
        raise KeyError(f"Unknown sample_id '{sample_id}'")
    img_path = SAMPLE_DATA_DIR / entry["filename"]
    img = cv2.imread(str(img_path))
    if img is None:
        raise FileNotFoundError(f"Could not read sample image {img_path}")
    return img


_orchestrator: Optional[FocusLearnOrchestrator] = None


def get_orchestrator() -> FocusLearnOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = FocusLearnOrchestrator()
    return _orchestrator


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_orchestrator()
    yield
    global _orchestrator
    if _orchestrator is not None:
        _orchestrator.close()
        _orchestrator = None


app = FastAPI(
    title="FocusLearn ASD Adaptive Learning API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if SAMPLE_DATA_DIR.exists():
    app.mount("/samples", StaticFiles(directory=str(SAMPLE_DATA_DIR)), name="samples")
if SAMPLE_VIDEOS_DIR.exists():
    app.mount("/sample_videos", StaticFiles(directory=str(SAMPLE_VIDEOS_DIR)), name="sample_videos")


@app.post("/api/auth/signup")
def signup(req: SignupRequest) -> Dict[str, Any]:
    try:
        user = supabase_store.create_user(
            email=req.email,
            password=req.password,
            full_name=req.full_name,
            role=req.role,
            student_id=req.student_id,
        )
        if user["role"] == "student":
            orch = get_orchestrator()
            orch.student_id = user["student_id"] or orch.student_id
            orch.student_name = user["name"]
        return user
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/profile/update")
def update_profile(req: ProfileUpdateRequest) -> Dict[str, Any]:
    supabase_store.update_user_profile(
        email=req.email,
        full_name=req.full_name,
        age=req.age,
        dob=req.dob,
        sensory_mode=req.sensory_mode,
        alert_threshold=req.alert_threshold,
    )
    return {
        "status": "updated",
        "email": req.email,
        "name": req.full_name,
        "age": req.age,
        "dob": req.dob,
        "sensoryMode": req.sensory_mode,
        "alertThreshold": req.alert_threshold,
    }


@app.post("/api/auth/login")
def login(req: LoginRequest) -> Dict[str, Any]:
    user = supabase_store.authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user["role"] == "student":
        orch = get_orchestrator()
        orch.student_id = user["student_id"] or orch.student_id
        orch.student_name = user["name"]
    return user


@app.post("/api/profile/update")
def update_profile(req: ProfileUpdateRequest) -> Dict[str, Any]:
    supabase_store.update_user_profile(
        email=req.email,
        full_name=req.full_name,
        age=req.age,
        dob=req.dob,
        sensory_mode=req.sensory_mode,
        alert_threshold=req.alert_threshold,
    )
    return {
        "status": "updated",
        "email": req.email,
        "name": req.full_name,
        "age": req.age,
        "dob": req.dob,
        "sensoryMode": req.sensory_mode,
        "alertThreshold": req.alert_threshold,
    }


@app.get("/api/health")
def health() -> Dict[str, Any]:
    orch = get_orchestrator()
    return {
        "status": "ok",
        "device": str(orch.ama.device),
        "emotion_mode": orch.aea.mode,
        "dtransformer_trained": orch.eaa.has_trained_weights,
        "is_calibrated": bool(orch.baseline and orch.baseline.is_calibrated),
        "supabase": supabase_store.health_check(),
    }


@app.get("/api/samples")
def list_samples() -> Dict[str, Any]:
    manifest_path = SAMPLE_DATA_DIR / "manifest.json"
    if not manifest_path.exists():
        return {"samples": []}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for item in manifest:
        item["image_url"] = f"/samples/{item['filename']}"
    return {"samples": manifest}


@app.get("/api/videos")
def list_videos() -> Dict[str, Any]:
    videos: List[Dict[str, Any]] = []
    manifest_path = SAMPLE_VIDEOS_DIR / "manifest.json"
    seen = set()
    if manifest_path.exists():
        for item in json.loads(manifest_path.read_text(encoding="utf-8")):
            fpath = SAMPLE_VIDEOS_DIR / item["filename"]
            if fpath.exists() and fpath.stat().st_size > 10000:
                item["video_url"] = f"/sample_videos/{item['filename']}"
                videos.append(item)
                seen.add(item["filename"])
    if SAMPLE_VIDEOS_DIR.exists():
        for mp4 in sorted(SAMPLE_VIDEOS_DIR.glob("*.mp4")):
            if mp4.name not in seen and mp4.stat().st_size > 500000:
                cap = cv2.VideoCapture(str(mp4))
                fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
                frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                cap.release()
                if frames > 10:
                    videos.append(
                        {
                            "id": mp4.stem,
                            "label": mp4.stem.replace("_", " ").title(),
                            "filename": mp4.name,
                            "video_url": f"/sample_videos/{mp4.name}",
                            "fps": round(fps, 1),
                            "duration_sec": round(frames / fps, 1),
                            "resolution": f"{w}x{h}",
                        }
                    )
    return {"videos": videos}


@app.get("/api/lessons")
def list_lessons() -> Dict[str, Any]:
    return {"lessons": LESSONS}


@app.post("/api/session/start")
def start_session(req: SessionStartRequest) -> Dict[str, Any]:
    orch = get_orchestrator()
    if req.emotion_mode:
        orch.set_emotion_mode(req.emotion_mode)
    orch.reset_session(student_name=req.student_name, lesson_id=req.lesson_id)
    return {
        "status": "started",
        "student_id": orch.student_id,
        "student_name": orch.student_name,
        "lesson_id": orch.lesson_id,
        "emotion_mode": orch.aea.mode,
    }


@app.post("/api/session/calibrate")
def calibrate_session(req: CalibrateRequest) -> Dict[str, Any]:
    orch = get_orchestrator()
    if req.sample_id:
        frame = _load_sample_bgr(req.sample_id)
    elif req.image_base64:
        frame = _decode_base64_bgr(req.image_base64)
    else:
        raise HTTPException(status_code=400, detail="Provide sample_id or image_base64")

    if req.instant:
        return orch.calibrate_instant_from_frame(frame)
    return orch.calibrate_frame(frame)


@app.post("/api/session/calibrate/clear")
def clear_calibration() -> Dict[str, Any]:
    orch = get_orchestrator()
    orch.clear_calibration()
    return {"status": "cleared", "is_calibrated": False}


@app.post("/api/analyze/frame")
def analyze_frame(req: AnalyzeFrameRequest) -> Dict[str, Any]:
    orch = get_orchestrator()
    if req.emotion_mode:
        orch.set_emotion_mode(req.emotion_mode)

    try:
        if req.sample_id:
            frame = _load_sample_bgr(req.sample_id)
        elif req.image_base64:
            frame = _decode_base64_bgr(req.image_base64)
        else:
            raise HTTPException(status_code=400, detail="Provide sample_id or image_base64")
    except (KeyError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return orch.process_frame(
        frame,
        ui_recently_active=req.ui_recently_active,
        lesson_id=req.lesson_id,
        repeat_for_window=req.repeat_for_window,
        reset_before_sample=req.reset_before_sample,
        bypass_cooldown=req.bypass_cooldown,
    )


@app.post("/api/intervention/break")
def request_break(lesson_id: str = "shapes") -> Dict[str, Any]:
    orch = get_orchestrator()
    cur_eng = orch.last_engagement.engagement_score if orch.last_engagement else 45.0
    payload = orch.ida.request_manual_break(cur_eng, lesson_id=lesson_id)
    orch.last_intervention = payload
    return {"intervention": payload.to_dict()}


@app.post("/api/intervention/complete")
def complete_intervention(req: CompleteInterventionRequest) -> Dict[str, Any]:
    orch = get_orchestrator()
    score = req.recovered_score
    if score is None:
        score = 78.0
    rec = orch.ida.complete_active_intervention(score)
    orch.last_intervention = None
    return {
        "status": "completed",
        "record": rec.to_dict() if rec else None,
        "recovered": bool(rec and rec.status == "RESOLVED"),
    }


@app.get("/api/teacher/dashboard")
def teacher_dashboard() -> Dict[str, Any]:
    return get_orchestrator().get_teacher_snapshot()


@app.get("/api/parent/summary")
def parent_summary() -> Dict[str, Any]:
    return get_orchestrator().get_parent_summary()


@app.get("/api/students")
def list_students() -> Dict[str, Any]:
    registered = supabase_store.list_students()
    seen = {s["student_id"] for s in registered}
    snapshot = get_orchestrator().get_teacher_snapshot()
    for s in snapshot["active_students"]:
        if s["student_id"] not in seen:
            registered.append({"student_id": s["student_id"], "student_name": s["student_name"]})
    return {"students": registered}


@app.get("/api/students/{student_id}/report")
def student_report(student_id: str) -> Dict[str, Any]:
    return supabase_store.get_student_report(student_id)


@app.get("/api/schedules")
def list_schedules(student_id: Optional[str] = None) -> Dict[str, Any]:
    return {"schedules": supabase_store.list_schedules(student_id=student_id)}


@app.post("/api/schedules")
def create_schedule(req: ScheduleCreateRequest) -> Dict[str, Any]:
    entry = supabase_store.create_schedule(
        title=req.title or "Scheduled Learning Session",
        target_student_id=req.target_student_id,
        scheduled_for=req.scheduled_for,
        ends_at=req.ends_at or "",
        meeting_type=req.meeting_type,
        notes=req.notes or "",
    )
    return {"schedule": entry}


@app.delete("/api/schedules/{schedule_id}")
def delete_schedule(schedule_id: str) -> Dict[str, Any]:
    supabase_store.delete_schedule(schedule_id)
    return {"status": "deleted", "id": schedule_id}


@app.websocket("/ws/session/{session_id}")
async def session_websocket(websocket: WebSocket, session_id: str) -> None:
    await websocket.accept()
    orch = get_orchestrator()
    try:
        while True:
            msg = await websocket.receive_json()
            if msg.get("emotion_mode"):
                orch.set_emotion_mode(msg["emotion_mode"])
            frame = _decode_base64_bgr(msg["image_base64"])
            if msg.get("calibrate"):
                cal_res = await asyncio.to_thread(orch.calibrate_frame, frame)
                await websocket.send_json({"type": "calibration", **cal_res})
            else:
                result = await asyncio.to_thread(
                    orch.process_frame,
                    frame,
                    bool(msg.get("ui_recently_active", False)),
                    msg.get("lesson_id") or orch.lesson_id,
                    1,
                )
                await websocket.send_json({"type": "telemetry", "session_id": session_id, **result})
    except WebSocketDisconnect:
        return
