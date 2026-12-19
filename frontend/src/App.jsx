import React, { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import confetti from "canvas-confetti";
import {
  BookOpen,
  Calendar,
  Camera,
  CameraOff,
  CheckCircle2,
  ClipboardList,
  Coffee,
  FileText,
  GraduationCap,
  LogOut,
  Printer,
  RefreshCw,
  Settings,
  Sliders,
  Sparkles,
  Users,
  Upload,
  Video,
  Zap,
} from "lucide-react";
import InterventionModal from "./components/InterventionModal.jsx";
import PipelineInspector from "./components/PipelineInspector.jsx";
import TeacherDashboard from "./components/TeacherDashboard.jsx";
import ParentDashboard from "./components/ParentDashboard.jsx";
import LoginScreen from "./components/LoginScreen.jsx";
import { CartoonBadge, CartoonFox, CartoonOwl, CartoonPanda } from "./components/CartoonStickers.jsx";
import SettingsPanel from "./components/SettingsPanel.jsx";
import CustomSelect from "./components/CustomSelect.jsx";

export default function App() {
  const [user, setUser] = useState(() => {
    try {
      const saved = sessionStorage.getItem("focuslearn_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const activeTab = user?.role || "student";
  const [mobileTab, setMobileTab] = useState("primary");
  const [lessons, setLessons] = useState([]);
  const [selectedLessonId, setSelectedLessonId] = useState("shapes");
  const [stepIdx, setStepIdx] = useState(0);
  const [quizChoice, setQuizChoice] = useState(null);

  const [samples, setSamples] = useState([]);
  const [videos, setVideos] = useState([]);
  const [activeSampleId, setActiveSampleId] = useState(null);
  const [activeVideoUrl, setActiveVideoUrl] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);

  const [emotionMode, setEmotionMode] = useState("vit");
  const [uiActive, setUiActive] = useState(false);
  const [isCalibrating, setIsCalibrating] = useState(false);
  const [calProgress, setCalProgress] = useState({ sample_count: 0, min_samples: 12 });

  const [isWebcamOn, setIsWebcamOn] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [teacherData, setTeacherData] = useState(null);
  const [parentData, setParentData] = useState(null);
  const [studentSchedules, setStudentSchedules] = useState([]);
  const [activeClassRoom, setActiveClassRoom] = useState(null);
  const [stickers, setStickers] = useState(["star", "owl"]);

  const videoRef = useRef(null);
  const sampleVideoRef = useRef(null);
  const streamRef = useRef(null);
  const wsRef = useRef(null);
  const wsInFlightRef = useRef(false);
  const manualBreakRef = useRef(null);
  const loopRef = useRef(null);
  const liveOptsRef = useRef({
    isCalibrating: false,
    uiActive: false,
    selectedLessonId: "shapes",
    emotionMode: "vit",
  });

  useEffect(() => {
    liveOptsRef.current = { isCalibrating, uiActive, selectedLessonId, emotionMode };
  }, [isCalibrating, uiActive, selectedLessonId, emotionMode]);

  useEffect(() => {
    Promise.all([
      fetch("/api/lessons").then((r) => r.json()),
      fetch("/api/samples").then((r) => r.json()),
      fetch("/api/videos").then((r) => r.json()),
    ])
      .then(([lData, sData, vData]) => {
        setLessons(lData.lessons || []);
        setSamples(sData.samples || []);
        setVideos(vData.videos || []);
      })
      .catch(() => {});
    return () => stopWebcam();
  }, []);

  useEffect(() => {
    if (!user) return;
    if (activeTab === "student") {
      fetch(`/api/schedules?student_id=${encodeURIComponent(user.student_id || "asd-learner-01")}`)
        .then((r) => r.json())
        .then((d) => setStudentSchedules(d.schedules || []))
        .catch(() => {});
    } else if (activeTab === "teacher") {
      fetch("/api/teacher/dashboard").then((r) => r.json()).then(setTeacherData).catch(() => {});
    } else if (activeTab === "parent") {
      fetch("/api/parent/summary").then((r) => r.json()).then(setParentData).catch(() => {});
    }
  }, [activeTab, result, user]);

  // Re-attach live MediaStream to <video> whenever view mounts or browser tab becomes visible again
  useEffect(() => {
    const attachStream = () => {
      if (isWebcamOn && streamRef.current && videoRef.current) {
        if (videoRef.current.srcObject !== streamRef.current) {
          videoRef.current.srcObject = streamRef.current;
        }
        videoRef.current.play().catch(() => {});
      }
    };
    attachStream();
    const onVisibility = () => {
      if (document.visibilityState === "visible") attachStream();
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, [isWebcamOn, activeTab, user]);

  const currentLesson = lessons.find((l) => l.id === selectedLessonId) || lessons[0];

  const markUiActive = () => {
    setUiActive(true);
  };

  const runSample = async (sample) => {
    stopWebcam();
    setActiveVideoUrl(null);
    setActiveSampleId(sample.id);
    setPreviewUrl(sample.image_url);
    setLoading(true);
    try {
      const res = await fetch("/api/analyze/frame", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sample_id: sample.id,
          lesson_id: selectedLessonId,
          ui_recently_active: uiActive,
          emotion_mode: emotionMode,
          repeat_for_window: 8,
          reset_before_sample: true,
          bypass_cooldown: true,
        }),
      });
      const data = await res.json();
      setResult(data);
    } finally {
      setLoading(false);
    }
  };

  const handleUploadImage = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    stopWebcam();
    const reader = new FileReader();
    reader.onload = async () => {
      const dataUrl = reader.result;
      setPreviewUrl(dataUrl);
      setActiveSampleId(null);
      setLoading(true);
      try {
        const res = await fetch("/api/analyze/frame", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            image_base64: dataUrl,
            lesson_id: selectedLessonId,
            ui_recently_active: uiActive,
            emotion_mode: emotionMode,
            repeat_for_window: 8,
            reset_before_sample: true,
            bypass_cooldown: true,
          }),
        });
        setResult(await res.json());
      } finally {
        setLoading(false);
      }
    };
    reader.readAsDataURL(file);
  };

  const calibrateFromActiveSample = async () => {
    if (!activeSampleId && !previewUrl) return;
    const payload = activeSampleId
      ? { sample_id: activeSampleId, instant: true }
      : { image_base64: previewUrl, instant: true };
    const res = await fetch("/api/session/calibrate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (data.status === "calibrated" && activeSampleId) {
      const sample = samples.find((s) => s.id === activeSampleId);
      if (sample) runSample(sample);
    }
  };

  const clearCalibration = async () => {
    await fetch("/api/session/calibrate/clear", { method: "POST" });
    if (activeSampleId) {
      const sample = samples.find((s) => s.id === activeSampleId);
      if (sample) runSample(sample);
    } else if (result) {
      setResult({ ...result, is_calibrated: false, baseline: null });
    }
  };

  const triggerManualBreak = async () => {
    const res = await fetch(`/api/intervention/break?lesson_id=${selectedLessonId}`, { method: "POST" });
    const data = await res.json();
    manualBreakRef.current = data.intervention;
    setResult((prev) => ({
      ...(prev || {}),
      intervention: data.intervention,
    }));
  };

  const completeIntervention = async (recoveredScore = 78) => {
    manualBreakRef.current = null;
    await fetch("/api/intervention/complete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ recovered_score: recoveredScore }),
    });
    setStickers((prev) => (prev.length < 8 ? [...prev, "trophy"] : prev));
    confetti({ particleCount: 40, spread: 60, origin: { y: 0.7 } });
    setResult((prev) =>
      prev
        ? {
            ...prev,
            intervention: {
              ...prev.intervention,
              triggered: false,
              intervention_type: "NONE",
              trigger_reason: "Post-intervention engagement recovered",
            },
          }
        : null
    );
  };

  const startWebcam = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
      });
      streamRef.current = stream;
      setIsWebcamOn(true);
      setActiveSampleId(null);

      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play().catch(() => {});
        }
      }, 60);

      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const ws = new WebSocket(`${proto}//${window.location.host}/ws/session/live-asd-01`);
      wsRef.current = ws;
      wsInFlightRef.current = false;

      ws.onmessage = (evt) => {
        wsInFlightRef.current = false;
        const msg = JSON.parse(evt.data);
        if (msg.type === "calibration") {
          setCalProgress({ sample_count: msg.sample_count, min_samples: msg.min_samples });
          if (msg.status === "calibrated") setIsCalibrating(false);
        } else if (msg.type === "telemetry") {
          setResult(
            manualBreakRef.current
              ? { ...msg, intervention: manualBreakRef.current }
              : msg
          );
        }
      };
      ws.onclose = () => {
        wsInFlightRef.current = false;
      };
      ws.onerror = () => {
        wsInFlightRef.current = false;
      };

      const canvas = document.createElement("canvas");
      loopRef.current = setInterval(() => {
        if (!videoRef.current || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
        if (wsInFlightRef.current) return; // Backpressure: never queue stale frames
        const v = videoRef.current;
        if (v.videoWidth === 0) return;
        canvas.width = 320;
        canvas.height = Math.round((v.videoHeight / v.videoWidth) * 320);
        const ctx = canvas.getContext("2d");
        ctx.drawImage(v, 0, 0, canvas.width, canvas.height);
        const frameB64 = canvas.toDataURL("image/jpeg", 0.72);
        const opts = liveOptsRef.current;
        wsInFlightRef.current = true;
        wsRef.current.send(
          JSON.stringify({
            image_base64: frameB64,
            calibrate: opts.isCalibrating,
            ui_recently_active: opts.uiActive,
            lesson_id: opts.selectedLessonId,
            emotion_mode: opts.emotionMode,
          })
        );
      }, 180);
    } catch {
      alert("Could not access webcam. On mobile, ensure HTTPS or localhost and camera permission.");
    }
  };

  const stopWebcam = () => {
    if (loopRef.current) {
      clearInterval(loopRef.current);
      loopRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.onmessage = null;
      wsRef.current.close();
      wsRef.current = null;
    }
    wsInFlightRef.current = false;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setIsWebcamOn(false);
    setIsCalibrating(false);
    if (!activeSampleId && !activeVideoUrl && !previewUrl) {
      setResult(null);
    }
  };

  const startVideoAnalysis = async (videoUrl) => {
    stopWebcam();
    setActiveSampleId(null);
    setPreviewUrl(null);
    setActiveVideoUrl(videoUrl);

    await fetch("/api/session/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lesson_id: selectedLessonId, emotion_mode: emotionMode }),
    });

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/session/video-demo`);
    wsRef.current = ws;
    ws.onmessage = (evt) => {
      const msg = JSON.parse(evt.data);
      if (msg.type === "telemetry") setResult(msg);
    };

    const canvas = document.createElement("canvas");
    loopRef.current = setInterval(() => {
      const v = sampleVideoRef.current;
      if (!v || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
      if (v.paused || v.ended || v.videoWidth === 0) return;
      canvas.width = 480;
      canvas.height = Math.round((v.videoHeight / v.videoWidth) * 480);
      const ctx = canvas.getContext("2d");
      ctx.drawImage(v, 0, 0, canvas.width, canvas.height);
      const frameB64 = canvas.toDataURL("image/jpeg", 0.8);
      const opts = liveOptsRef.current;
      wsRef.current.send(
        JSON.stringify({
          image_base64: frameB64,
          calibrate: false,
          ui_recently_active: opts.uiActive,
          lesson_id: opts.selectedLessonId,
          emotion_mode: opts.emotionMode,
        })
      );
    }, 350);
  };

  const handleUploadVideo = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const objUrl = URL.createObjectURL(file);
    startVideoAnalysis(objUrl);
  };

  const resetAll = async () => {
    stopWebcam();
    setActiveVideoUrl(null);
    await fetch("/api/session/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lesson_id: selectedLessonId, emotion_mode: emotionMode }),
    });
    setResult(null);
    setActiveSampleId(null);
    setPreviewUrl(null);
    setQuizChoice(null);
  };

  const refreshTeacher = () => {
    fetch("/api/teacher/dashboard").then((r) => r.json()).then(setTeacherData).catch(() => {});
  };

  const refreshParent = () => {
    fetch("/api/parent/summary").then((r) => r.json()).then(setParentData).catch(() => {});
  };

  const handleLogin = (userData) => {
    try {
      sessionStorage.setItem("focuslearn_user", JSON.stringify(userData));
    } catch {}
    setMobileTab("primary");
    setUser(userData);
  };

  const handleLogout = () => {
    stopWebcam();
    try {
      sessionStorage.removeItem("focuslearn_user");
    } catch {}
    setUser(null);
  };

  if (!user) {
    return <LoginScreen onLogin={handleLogin} />;
  }

  const roleBadge =
    activeTab === "teacher"
      ? { label: "Teacher Console", icon: Users, cls: "bg-violet-50 text-violet-700 border-violet-200" }
      : activeTab === "parent"
      ? { label: "Parent & IEP Portal", icon: FileText, cls: "bg-emerald-50 text-emerald-700 border-emerald-200" }
      : { label: "Student Portal", icon: BookOpen, cls: "bg-blue-50 text-blue-700 border-blue-200" };
  const RoleIcon = roleBadge.icon;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Modern Navigation Header */}
      <header className="no-print sticky top-0 z-50 glass-panel shadow-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3">
          <div className="flex items-center justify-between gap-3">
            {/* Logo & Branding */}
            <div className="flex items-center gap-3">
              <div className="relative">
                <div className="w-10 h-10 sm:w-11 sm:h-11 rounded-2xl bg-gradient-to-br from-blue-600 to-violet-600 flex items-center justify-center shadow-md">
                  <Sparkles className="w-5 h-5 text-white" />
                </div>
                <div
                  title="4-Agent Pipeline Ready"
                  className="absolute -bottom-0.5 -right-0.5 w-3.5 h-3.5 bg-emerald-500 rounded-full border-2 border-white"
                />
              </div>
              <div>
                <h1 className="text-base sm:text-lg font-bold tracking-tight text-slate-900">
                  Focus<span className="gradient-text">Learn</span>
                </h1>
                <p className="text-[11px] text-slate-500 font-medium hidden sm:block">
                  Agentic AI Adaptive Learning • Special Education
                </p>
              </div>
            </div>

            {/* Desktop Role Section Navigation */}
            <nav className="hidden lg:flex items-center gap-1 bg-slate-100/90 p-1 rounded-xl border border-slate-200/70">
              {(activeTab === "teacher"
                ? [
                    { id: "primary", label: "Live Grid" },
                    { id: "secondary", label: "Telemetry" },
                    { id: "tertiary", label: "Schedules & Alerts" },
                    { id: "settings", label: "Settings" },
                  ]
                : activeTab === "parent"
                ? [
                    { id: "primary", label: "Overview" },
                    { id: "secondary", label: "Emotions" },
                    { id: "tertiary", label: "IEP & Tips" },
                    { id: "settings", label: "Settings" },
                  ]
                : [
                    { id: "primary", label: "Lesson" },
                    { id: "secondary", label: "Camera & AI" },
                    { id: "tertiary", label: "Samples" },
                    { id: "settings", label: "Settings" },
                  ]
              ).map((item) => (
                <button
                  key={item.id}
                  onClick={() => {
                    setMobileTab(item.id);
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                    mobileTab === item.id
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </nav>

            {/* Authenticated Role Badge & Sign Out */}
            <div className="flex items-center gap-2 sm:gap-3">
              <div className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-semibold ${roleBadge.cls}`}>
                <RoleIcon className="w-3.5 h-3.5" />
                <span>{roleBadge.label}</span>
              </div>
              <span className="hidden md:inline text-xs font-medium text-slate-600">
                {user.name}
              </span>
              <button onClick={handleLogout} className="btn-secondary text-xs px-3 py-1.5">
                <LogOut className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Sign Out</span>
              </button>
            </div>
          </div>
        </div>
      </header>

      <main className={`max-w-7xl mx-auto px-4 sm:px-6 py-6 pb-24 md:pb-8 ${activeTab === "student" ? "bg-gradient-to-br from-amber-100/60 via-sky-100/50 to-emerald-100/60 rounded-3xl my-3 border-2 border-amber-200/70 shadow-sm" : ""}`}>
        {mobileTab === "settings" ? (
          <SettingsPanel
            user={user}
            onUpdateUser={(updated) => {
              setUser(updated);
              try {
                sessionStorage.setItem("focuslearn_user", JSON.stringify(updated));
              } catch {}
            }}
          />
        ) : activeTab === "student" && activeClassRoom ? (
          <div className="grid lg:grid-cols-12 gap-6 items-start animate-fade-in">
            <div className="lg:col-span-7 space-y-5">
              <div className="dashboard-card p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-violet-100 text-violet-700">
                      {activeClassRoom.meeting_type}
                    </span>
                    <h2 className="text-xl font-bold text-slate-900 mt-2">{activeClassRoom.title}</h2>
                    <p className="text-xs text-slate-500 mt-1">
                      {activeClassRoom.scheduled_for.replace("T", " • ")}
                      {activeClassRoom.ends_at ? ` → ${activeClassRoom.ends_at.replace("T", " • ")}` : ""}
                    </p>
                  </div>
                  <button
                    onClick={() => {
                      stopWebcam();
                      setActiveClassRoom(null);
                    }}
                    className="btn-secondary"
                  >
                    ← Back to Dashboard
                  </button>
                </div>

                {activeClassRoom.notes && (
                  <div className="rounded-xl bg-blue-50/70 border border-blue-100 p-4 text-xs text-slate-700">
                    <strong>Teacher Note:</strong> {activeClassRoom.notes}
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-3 pt-2">
                  <button
                    onClick={isWebcamOn ? stopWebcam : startWebcam}
                    className={
                      isWebcamOn
                        ? "inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 cursor-pointer"
                        : "btn-primary px-5 py-2.5"
                    }
                  >
                    {isWebcamOn ? <CameraOff className="w-4 h-4" /> : <Camera className="w-4 h-4" />}
                    {isWebcamOn ? "Leave & Stop Camera" : "Join Class & Start Camera"}
                  </button>
                  <button
                    onClick={triggerManualBreak}
                    className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-orange-500 to-rose-500 text-white text-xs font-semibold cursor-pointer"
                  >
                    <Coffee className="w-4 h-4" /> Break Time
                  </button>
                </div>
              </div>

              <InterventionModal intervention={result?.intervention} onComplete={completeIntervention} />
            </div>

            <div className="lg:col-span-5">
              <PipelineInspector
                result={result}
                previewImageUrl={previewUrl}
                activeVideoUrl={activeVideoUrl}
                videoRef={videoRef}
                sampleVideoRef={sampleVideoRef}
                isWebcamMode={isWebcamOn}
              />
            </div>
          </div>
        ) : activeTab === "student" && (
          <div className="space-y-6">
            {/* Kid-Friendly Student Welcome Banner */}
            {mobileTab === "primary" && (
              <div className="rounded-3xl bg-gradient-to-r from-sky-400 via-indigo-400 to-purple-400 p-5 text-white shadow-md border-4 border-white flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                  <img
                    src="/student-avatar.png"
                    alt="Student Buddy"
                    className="w-14 h-14 rounded-2xl bg-white/90 p-1 object-contain shadow-sm"
                  />
                  <div>
                    <h2 className="text-lg sm:text-xl font-extrabold tracking-tight">
                      Hi {user.name}! Ready to learn &amp; play?
                    </h2>
                    <p className="text-xs text-white/90 font-medium">
                      Your animal buddies are cheering for you today!
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 bg-white/20 backdrop-blur-xs px-3 py-1.5 rounded-2xl">
                  <CartoonPanda size={42} />
                  <CartoonFox size={42} />
                  <CartoonOwl size={42} running />
                </div>
              </div>
            )}

          <div className="grid lg:grid-cols-12 gap-6 items-start">
            {/* Left Column: Learning Experience */}
            <div className={`lg:col-span-7 space-y-6 animate-fade-in ${mobileTab === "secondary" ? "hidden" : "block"}`}>
              {/* Calibration Status Bar */}
              <div className={`rounded-3xl bg-white/95 border-2 border-amber-200 p-5 shadow-sm ${mobileTab === "primary" ? "block" : "hidden"}`}>
                <div className="flex items-center justify-between gap-4 flex-wrap">
                  <div className="flex items-center gap-3">
                    <div
                      className={`p-2.5 rounded-xl ${
                        result?.is_calibrated ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"
                      }`}
                    >
                      <Sliders className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-sm font-bold text-slate-900">
                        Personal ASD Calibration:{" "}
                        <span className={result?.is_calibrated ? "text-emerald-600" : "text-amber-600"}>
                          {result?.is_calibrated ? "Active ✓" : "Not Calibrated"}
                        </span>
                      </div>
                      <div className="text-xs text-slate-500 mt-0.5">
                        {result?.baseline
                          ? `Baseline: Yaw ${result.baseline.yaw.toFixed(1)}° • EAR ${result.baseline.ear.toFixed(3)}`
                          : "Respects individual posture and eye shape"}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 flex-wrap">
                    {isWebcamOn ? (
                      <button onClick={() => setIsCalibrating(true)} className="btn-primary">
                        {isCalibrating
                          ? `Calibrating ${calProgress.sample_count}/${calProgress.min_samples}`
                          : "Calibrate Live"}
                      </button>
                    ) : (
                      <button
                        onClick={calibrateFromActiveSample}
                        disabled={!activeSampleId && !previewUrl}
                        className="btn-primary"
                      >
                        Calibrate Current
                      </button>
                    )}

                    {result?.is_calibrated && (
                      <button onClick={clearCalibration} className="btn-secondary">
                        Clear
                      </button>
                    )}

                    <button
                      onClick={triggerManualBreak}
                      className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-orange-500 to-rose-500 text-white text-xs font-semibold shadow-sm hover:shadow-md hover:from-orange-600 hover:to-rose-600 transition-all cursor-pointer"
                    >
                      <Coffee className="w-4 h-4" />
                      Break Time
                    </button>
                  </div>
                </div>
              </div>

              {/* Intervention Modal */}
              <InterventionModal intervention={result?.intervention} onComplete={completeIntervention} />

              {/* Lesson Card */}
              <div className={`rounded-3xl bg-white/95 border-2 border-sky-200 p-6 shadow-sm ${mobileTab === "primary" ? "block" : "hidden"}`}>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
                  <div className="flex items-center gap-3">
                    <div className="p-2.5 rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-sm">
                      <GraduationCap className="w-5 h-5" />
                    </div>
                    <div>
                      <span className="text-[11px] font-bold uppercase tracking-wider text-blue-600">
                        Today&apos;s Lesson
                      </span>
                      <h2 className="text-lg font-bold text-slate-900">
                        {currentLesson?.title || "Shapes & Visual Patterns"}
                      </h2>
                    </div>
                  </div>
                  <CustomSelect
                    className="min-w-[210px]"
                    value={selectedLessonId}
                    onChange={(val) => {
                      setSelectedLessonId(val);
                      setStepIdx(0);
                      setQuizChoice(null);
                      markUiActive();
                    }}
                    options={lessons.map((l) => ({ value: l.id, label: l.title }))}
                  />
                </div>

                {currentLesson && (
                  <>
                    <div className="bg-gradient-to-br from-blue-50/70 to-indigo-50/50 rounded-2xl p-6 space-y-4 border border-blue-100">
                      <div className="flex items-start justify-between gap-4">
                        <div className="space-y-2">
                          <h3 className="text-base font-bold text-slate-900">
                            {currentLesson.steps[stepIdx]?.heading}
                          </h3>
                          <p className="text-sm text-slate-700 leading-relaxed">
                            {currentLesson.steps[stepIdx]?.body}
                          </p>
                        </div>
                        <div className="shrink-0 w-16 h-16 rounded-2xl bg-white border border-blue-100 shadow-xs flex items-center justify-center">
                          {currentLesson.steps[stepIdx]?.shape === "triangle" && (
                            <div className="w-0 h-0 border-l-[18px] border-r-[18px] border-b-[32px] border-l-transparent border-r-transparent border-b-indigo-500 animate-float-gentle" />
                          )}
                          {currentLesson.steps[stepIdx]?.shape === "square" && (
                            <div className="w-9 h-9 rounded-lg bg-violet-500 animate-float-gentle" />
                          )}
                          {currentLesson.steps[stepIdx]?.shape === "circle" && (
                            <div className="w-10 h-10 rounded-full bg-sky-500 animate-float-gentle" />
                          )}
                          {currentLesson.steps[stepIdx]?.shape?.startsWith("apple") && (
                            <CartoonOwl size={46} running />
                          )}
                        </div>
                      </div>

                      <div className="flex items-center justify-between pt-4 border-t border-blue-100/80">
                        <button
                          onClick={() => {
                            setStepIdx((i) => Math.max(0, i - 1));
                            markUiActive();
                          }}
                          disabled={stepIdx === 0}
                          className="btn-secondary"
                        >
                          ← Previous
                        </button>
                        <span className="text-xs font-semibold text-slate-600 bg-white px-3.5 py-1.5 rounded-full border border-slate-200/80">
                          Step {stepIdx + 1} of {currentLesson.steps.length}
                        </span>
                        <button
                          onClick={() => {
                            setStepIdx((i) => Math.min(currentLesson.steps.length - 1, i + 1));
                            markUiActive();
                          }}
                          disabled={stepIdx === currentLesson.steps.length - 1}
                          className="btn-primary"
                        >
                          Next →
                        </button>
                      </div>
                    </div>

                    {/* Quick Check */}
                    <div className="mt-5 pt-5 border-t border-slate-100 space-y-3">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <p className="text-sm font-semibold text-slate-900">{currentLesson.question.prompt}</p>
                        <div className="inline-flex items-center gap-1.5 bg-amber-50 border border-amber-200 px-3 py-1 rounded-full text-xs font-bold text-amber-800">
                          <span>Badges:</span>
                          {stickers.map((st, idx) => (
                            <CartoonBadge key={idx} kind={st} size={24} />
                          ))}
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2.5">
                        {currentLesson.question.options.map((opt) => {
                          const isSelected = quizChoice === opt;
                          const isCorrect = opt === currentLesson.question.answer;
                          return (
                            <motion.button
                              key={opt}
                              whileHover={{ scale: 1.04 }}
                              whileTap={{ scale: 0.96 }}
                              onClick={() => {
                                setQuizChoice(opt);
                                markUiActive();
                                if (opt === currentLesson.question.answer) {
                                  setStickers((prev) => (prev.length < 8 ? [...prev, "rocket"] : prev));
                                  confetti({ particleCount: 35, spread: 55, origin: { y: 0.75 } });
                                }
                              }}
                              className={`px-4 py-2.5 rounded-xl border text-xs font-semibold transition-colors cursor-pointer ${
                                isSelected
                                  ? isCorrect
                                    ? "bg-emerald-50 border-emerald-400 text-emerald-700 shadow-xs"
                                    : "bg-amber-50 border-amber-300 text-amber-800 shadow-xs"
                                  : "bg-white border-slate-200 hover:border-blue-400 hover:bg-blue-50/50 text-slate-700"
                              }`}
                            >
                              {opt}
                            </motion.button>
                          );
                        })}
                      </div>
                      {quizChoice && (
                        <p className="text-xs font-medium text-slate-700 flex items-center gap-2 bg-emerald-50 border border-emerald-200 px-3.5 py-2.5 rounded-xl">
                          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                          {quizChoice === currentLesson.question.answer
                            ? "Perfect! That's correct."
                            : "Good try! Review the step above."}
                        </p>
                      )}
                    </div>
                  </>
                )}
              </div>

              {/* Upcoming Teacher-Scheduled Classes & Meetings */}
              {studentSchedules.length > 0 && (
                <div className={`rounded-3xl bg-white/95 border-2 border-violet-200 p-5 space-y-3 shadow-sm ${mobileTab === "primary" ? "block" : "hidden"}`}>
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <Calendar className="w-4 h-4 text-violet-600" />
                      Upcoming Classes &amp; Meetings
                    </h3>
                    <span className="text-[11px] font-semibold text-violet-700 bg-violet-50 px-2.5 py-0.5 rounded-full">
                      {studentSchedules.length} scheduled
                    </span>
                  </div>
                  <div className="grid sm:grid-cols-2 gap-2.5">
                    {studentSchedules.map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => setActiveClassRoom(m)}
                        className="rounded-xl border border-slate-200 bg-slate-50/70 hover:border-violet-400 hover:bg-violet-50/40 p-3.5 space-y-1.5 text-left transition-all cursor-pointer group"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-slate-900 group-hover:text-violet-700">{m.title}</span>
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-violet-100 text-violet-700 shrink-0">
                            {m.meeting_type}
                          </span>
                        </div>
                        <div className="text-[11px] text-slate-600">
                          {m.scheduled_for.replace("T", " • ")}
                          {m.ends_at ? ` → ${m.ends_at.replace("T", " • ")}` : ""}
                        </div>
                        <div className="text-[11px] font-semibold text-violet-600">
                          Click to Attend Class →
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Test Samples Gallery */}
              <div className={`rounded-3xl bg-white/95 border-2 border-emerald-200 p-6 shadow-sm ${mobileTab === "tertiary" ? "block" : "hidden"}`}>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
                  <div>
                    <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                      <Zap className="w-4 h-4 text-amber-500" />
                      Sensor Input &amp; Dataset Testing
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Real ASD dataset samples (FER-Autism / FADC) or live webcam stream
                    </p>
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <label className="btn-secondary text-xs">
                      <Upload className="w-3.5 h-3.5" />
                      Image
                      <input type="file" accept="image/*" onChange={handleUploadImage} className="hidden" />
                    </label>
                    <label className="btn-secondary text-xs">
                      <Video className="w-3.5 h-3.5" />
                      Video
                      <input type="file" accept="video/*" onChange={handleUploadVideo} className="hidden" />
                    </label>
                    <button
                      onClick={isWebcamOn ? stopWebcam : startWebcam}
                      className={
                        isWebcamOn
                          ? "inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 transition-all cursor-pointer shadow-sm"
                          : "btn-primary"
                      }
                    >
                      {isWebcamOn ? <CameraOff className="w-4 h-4" /> : <Camera className="w-4 h-4" />}
                      {isWebcamOn ? "Stop Webcam" : "Start Webcam"}
                    </button>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 py-3 mb-4 border-y border-slate-100">
                  <label className="inline-flex items-center gap-2 cursor-pointer group">
                    <input
                      type="checkbox"
                      checked={uiActive}
                      onChange={(e) => setUiActive(e.target.checked)}
                      className="w-4 h-4 rounded border-slate-300 text-blue-600 focus:ring-2 focus:ring-blue-500"
                    />
                    <span className="text-xs font-semibold text-slate-700 group-hover:text-slate-900">
                      UI Activity Mode
                    </span>
                  </label>
                  <div className="flex items-center gap-2.5">
                    <span className="text-xs text-slate-500 font-medium">Emotion Model:</span>
                    <CustomSelect
                      className="min-w-[190px]"
                      value={emotionMode}
                      onChange={setEmotionMode}
                      options={[
                        { value: "ensemble", label: "Ensemble (Swin + ViT)" },
                        { value: "vit", label: "Fast FER-ViT" },
                      ]}
                    />
                    <button
                      onClick={resetAll}
                      title="Reset session"
                      className="btn-secondary p-2"
                    >
                      <RefreshCw className="w-3.5 h-3.5 text-slate-600" />
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {samples.map((s) => (
                    <button
                      key={s.id}
                      onClick={() => runSample(s)}
                      disabled={loading}
                      className={`rounded-xl border p-3 transition-all flex items-center gap-3 text-left cursor-pointer ${
                        activeSampleId === s.id
                          ? "border-blue-500 bg-blue-50/70 ring-2 ring-blue-500/20 shadow-xs"
                          : "border-slate-200 bg-white hover:border-blue-300 hover:shadow-xs"
                      }`}
                    >
                      <img
                        src={s.image_url}
                        alt={s.label}
                        className="w-12 h-12 rounded-lg object-cover bg-slate-100 shrink-0"
                      />
                      <div className="min-w-0 flex-1">
                        <div className="text-xs font-bold text-slate-900 truncate">{s.label}</div>
                        <div className="text-[10px] text-slate-500 truncate">{s.source}</div>
                      </div>
                    </button>
                  ))}
                </div>

                {videos.length > 0 && (
                  <div className="mt-5 pt-4 border-t border-slate-100 space-y-2.5">
                    <div className="text-xs font-bold text-slate-800 flex items-center gap-2">
                      <Video className="w-4 h-4 text-blue-600" />
                      Video Clips (Real-time Analysis)
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {videos.map((v) => (
                        <button
                          key={v.id}
                          onClick={() => startVideoAnalysis(v.video_url)}
                          className={`px-3.5 py-2 rounded-xl border text-xs font-semibold transition-all cursor-pointer ${
                            activeVideoUrl === v.video_url
                              ? "border-violet-500 bg-violet-50 text-violet-700 shadow-xs"
                              : "border-slate-200 bg-white hover:border-violet-300 text-slate-700"
                          }`}
                        >
                          ▶ {v.label} ({v.duration_sec}s)
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Right Column: AI Pipeline */}
            <div className={`animate-fade-in ${mobileTab === "secondary" ? "lg:col-span-12" : "lg:col-span-5 hidden lg:block"}`}>
              <PipelineInspector
                result={result}
                previewImageUrl={previewUrl}
                activeVideoUrl={activeVideoUrl}
                videoRef={videoRef}
                sampleVideoRef={sampleVideoRef}
                isWebcamMode={isWebcamOn}
              />
            </div>
          </div>
          </div>
        )}

        {/* TAB 2: TEACHER CONSOLE */}
        {activeTab === "teacher" && (
          <TeacherDashboard
            teacherData={teacherData}
            onRefresh={refreshTeacher}
            onTriggerBreak={triggerManualBreak}
            mobileTab={mobileTab}
          />
        )}

        {/* TAB 3: PARENT REPORTS */}
        {activeTab === "parent" && (
          <ParentDashboard parentData={parentData} onRefresh={refreshParent} mobileTab={mobileTab} />
        )}
      </main>

      {/* Mobile Bottom Navigation Bar (Role-Specific Tabs) */}
      <nav className="no-print md:hidden fixed bottom-0 inset-x-0 z-50 glass-panel border-t border-slate-200 px-2 py-1.5 shadow-lg">
        <div className="grid grid-cols-4 gap-1 max-w-md mx-auto">
          {(activeTab === "teacher"
            ? [
                { id: "primary", label: "Live Grid", icon: Users },
                { id: "secondary", label: "Telemetry", icon: Zap },
                { id: "tertiary", label: "Alerts", icon: ClipboardList },
                { id: "settings", label: "Settings", icon: Settings },
              ]
            : activeTab === "parent"
            ? [
                { id: "primary", label: "Overview", icon: Sparkles },
                { id: "secondary", label: "Emotions", icon: FileText },
                { id: "tertiary", label: "IEP & Tips", icon: CheckCircle2 },
                { id: "settings", label: "Settings", icon: Settings },
              ]
            : [
                { id: "primary", label: "Lesson", icon: BookOpen },
                { id: "secondary", label: "Camera", icon: Camera },
                { id: "tertiary", label: "Samples", icon: Zap },
                { id: "settings", label: "Settings", icon: Settings },
              ]
          ).map((item) => {
            const Icon = item.icon;
            const active = mobileTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setMobileTab(item.id)}
                className={`flex flex-col items-center justify-center py-2 px-2 rounded-xl text-[11px] font-semibold transition-all cursor-pointer ${
                  active
                    ? "bg-blue-50 text-blue-700"
                    : "text-slate-500 hover:text-slate-800"
                }`}
              >
                <Icon className="w-4 h-4 mb-0.5" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
