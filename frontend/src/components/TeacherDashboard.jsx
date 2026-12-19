import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Eye,
  HeartHandshake,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  Users,
  X,
} from "lucide-react";
import CustomSelect from "./CustomSelect.jsx";

const CARD_STYLES = {
  red: {
    wrapper: "border-rose-200 bg-gradient-to-br from-rose-50/90 to-white",
    badge: "bg-rose-100 text-rose-700 border-rose-200",
    dot: "bg-rose-500",
    label: "Intervention Active",
  },
  amber: {
    wrapper: "border-amber-200 bg-gradient-to-br from-amber-50/90 to-white",
    badge: "bg-amber-100 text-amber-800 border-amber-200",
    dot: "bg-amber-500",
    label: "Mild Disengagement",
  },
  green: {
    wrapper: "border-emerald-200 bg-gradient-to-br from-emerald-50/80 to-white",
    badge: "bg-emerald-100 text-emerald-700 border-emerald-200",
    dot: "bg-emerald-500",
    label: "Focused & Calm",
  },
};

function TelemetryChart({ series }) {
  if (!series || series.length < 2) {
    return (
      <div className="h-44 rounded-xl bg-slate-50 border border-dashed border-slate-200 flex items-center justify-center text-xs text-slate-500">
        Stream frames or run samples in the Student Portal to populate live telemetry curves.
      </div>
    );
  }

  const width = 640;
  const height = 170;
  const padX = 28;
  const padY = 18;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const toPoints = (key) =>
    series
      .map((pt, i) => {
        const x = padX + (i / Math.max(1, series.length - 1)) * plotW;
        const val = Math.max(0, Math.min(100, Number(pt[key] ?? 0)));
        const y = padY + plotH - (val / 100) * plotH;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

  return (
    <div className="space-y-2">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-44 overflow-visible">
        {[0, 25, 50, 75, 100].map((tick) => {
          const y = padY + plotH - (tick / 100) * plotH;
          return (
            <g key={tick}>
              <line x1={padX} y1={y} x2={width - padX} y2={y} stroke="#e2e8f0" strokeDasharray="3 3" />
              <text x={4} y={y + 3} fontSize="10" fill="#94a3b8">
                {tick}
              </text>
            </g>
          );
        })}
        <polyline
          fill="none"
          stroke="#0284c7"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          points={toPoints("attention")}
        />
        <polyline
          fill="none"
          stroke="#7c3aed"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          points={toPoints("engagement")}
        />
      </svg>
      <div className="flex items-center justify-end gap-5 text-xs font-medium text-slate-600">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-0.5 bg-sky-600 rounded-full" /> Attention (AMA)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-0.5 bg-violet-600 rounded-full" /> Engagement (EAA)
        </span>
      </div>
    </div>
  );
}

export default function TeacherDashboard({ teacherData, onRefresh, onTriggerBreak, mobileTab = "primary" }) {
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [acknowledgedIds, setAcknowledgedIds] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [allStudents, setAllStudents] = useState([]);
  const [studentFilter, setStudentFilter] = useState("");
  const [showAllStudents, setShowAllStudents] = useState(false);
  const [selectedStudentId, setSelectedStudentId] = useState(null);
  const [studentReport, setStudentReport] = useState(null);
  const [loadingReport, setLoadingReport] = useState(false);
  const [showScheduleForm, setShowScheduleForm] = useState(false);
  const [schedTitle, setSchedTitle] = useState("Visual Shapes & Focus Check-in");
  const [schedTarget, setSchedTarget] = useState("all");
  const [schedType, setSchedType] = useState("Live Class");
  const [schedTime, setSchedTime] = useState("2026-12-20T10:00");
  const [schedEndTime, setSchedEndTime] = useState("2026-12-20T10:45");
  const [schedNotes, setSchedNotes] = useState("");
  const [savingSched, setSavingSched] = useState(false);

  const loadSchedules = () => {
    fetch("/api/schedules")
      .then((r) => r.json())
      .then((d) => setSchedules(d.schedules || []))
      .catch(() => {});
  };

  const loadAllStudents = () => {
    fetch("/api/students")
      .then((r) => r.json())
      .then((d) => setAllStudents(d.students || []))
      .catch(() => {});
  };

  const selectStudent = async (studentId) => {
    setSelectedStudentId(studentId);
    setLoadingReport(true);
    try {
      const res = await fetch(`/api/students/${encodeURIComponent(studentId)}/report`);
      setStudentReport(await res.json());
    } finally {
      setLoadingReport(false);
    }
  };

  useEffect(() => {
    loadSchedules();
    loadAllStudents();
  }, []);

  const handleCreateSchedule = async (e) => {
    e.preventDefault();
    setSavingSched(true);
    try {
      await fetch("/api/schedules", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: schedTitle,
          target_student_id: schedTarget,
          scheduled_for: schedTime,
          ends_at: schedEndTime,
          meeting_type: schedType,
          notes: schedNotes,
        }),
      });
      setShowScheduleForm(false);
      setSchedNotes("");
      loadSchedules();
    } finally {
      setSavingSched(false);
    }
  };

  const handleDeleteSchedule = async (id) => {
    await fetch(`/api/schedules/${id}`, { method: "DELETE" });
    loadSchedules();
  };

  const openScheduleForStudent = (studentId) => {
    setSchedTarget(studentId);
    setSchedType(studentId === "all" ? "Live Class" : "1-on-1 Check-in");
    setShowScheduleForm(true);
  };

  const students = teacherData?.active_students || [];
  const interventions = teacherData?.recent_interventions || [];
  const series = teacherData?.telemetry_series || [];

  const filteredInterventions = interventions.filter((row) =>
    statusFilter === "ALL" ? true : row.status === statusFilter
  );

  const avgEngagement = students.length
    ? (students.reduce((acc, s) => acc + (s.engagement_score || 0), 0) / students.length).toFixed(1)
    : "0.0";
  const activeAlerts = students.filter((s) => s.card_color === "red" || s.teacher_alert).length;
  const resolvedCount = interventions.filter((r) => r.status === "RESOLVED").length;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Top Toolbar & KPIs */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2.5">
            <Users className="w-5 h-5 text-violet-600" />
            Educator Monitoring Console
          </h2>
          <p className="text-xs text-slate-600 mt-1">
            Real-time 4-agent classroom telemetry, persistent disengagement alerts, and intervention logs
          </p>
        </div>
        <div className="flex items-center gap-2.5 flex-wrap">
          <button onClick={() => openScheduleForStudent("all")} className="btn-secondary">
            <Calendar className="w-3.5 h-3.5 text-violet-600" />
            Schedule Class / Meeting
          </button>
          <button onClick={onRefresh} className="btn-secondary">
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh Telemetry
          </button>
          <button onClick={onTriggerBreak} className="btn-primary">
            <HeartHandshake className="w-4 h-4" />
            Dispatch Class Pause
          </button>
        </div>
      </div>

      {/* Schedule Class / Meeting Modal Dialog */}
      {showScheduleForm && (
        <div
          className="fixed inset-0 z-50 bg-slate-900/45 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={() => setShowScheduleForm(false)}
        >
          <div
            className="w-full max-w-lg rounded-2xl bg-white border border-slate-200 shadow-2xl p-6 space-y-4 animate-fade-in"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Calendar className="w-4 h-4 text-violet-600" />
                Schedule Class or 1-on-1 Meeting
              </h3>
              <button onClick={() => setShowScheduleForm(false)} className="btn-secondary p-1.5">
                <X className="w-4 h-4" />
              </button>
            </div>

          <form onSubmit={handleCreateSchedule} className="grid sm:grid-cols-2 gap-4">
            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700">Session Title</label>
              <input
                type="text"
                required
                value={schedTitle}
                onChange={(e) => setSchedTitle(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-medium"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700">Assign To</label>
              <CustomSelect
                value={schedTarget}
                onChange={setSchedTarget}
                options={[
                  { value: "all", label: "All Students (Whole Class)" },
                  ...students.map((st) => ({ value: st.student_id, label: st.student_name })),
                ]}
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700">Meeting Type</label>
              <CustomSelect
                value={schedType}
                onChange={setSchedType}
                options={[
                  { value: "Live Class", label: "Live Class" },
                  { value: "1-on-1 Check-in", label: "1-on-1 Check-in" },
                  { value: "Parent-Teacher IEP", label: "Parent-Teacher IEP" },
                ]}
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700">Start Date &amp; Time</label>
              <input
                type="datetime-local"
                required
                value={schedTime}
                onChange={(e) => setSchedTime(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-medium"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700">End Date &amp; Time</label>
              <input
                type="datetime-local"
                required
                value={schedEndTime}
                onChange={(e) => setSchedEndTime(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-medium"
              />
            </div>

            <div className="sm:col-span-2 space-y-1">
              <label className="text-xs font-semibold text-slate-700">Notes (Optional)</label>
              <input
                type="text"
                value={schedNotes}
                onChange={(e) => setSchedNotes(e.target.value)}
                placeholder="e.g., Bring visual shape cards"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs"
              />
            </div>

            <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowScheduleForm(false)} className="btn-secondary">
                Cancel
              </button>
              <button type="submit" disabled={savingSched} className="btn-primary">
                <Plus className="w-4 h-4" />
                {savingSched ? "Scheduling..." : "Confirm Schedule"}
              </button>
            </div>
          </form>
          </div>
        </div>
      )}

      {/* KPI Cards */}
      <div className={`grid grid-cols-2 lg:grid-cols-4 gap-4 ${mobileTab === "primary" ? "grid" : "hidden"}`}>
        <div className="dashboard-card p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Active Learners</span>
            <Users className="w-4 h-4 text-blue-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-2">{students.length}</div>
          <div className="text-[11px] text-emerald-600 font-medium mt-1">Live WebSocket stream</div>
        </div>

        <div className="dashboard-card p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Avg Engagement</span>
            <Activity className="w-4 h-4 text-violet-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-2">{avgEngagement}</div>
          <div className="text-[11px] text-slate-500 font-medium mt-1">Target threshold ≥ 50.0</div>
        </div>

        <div className="dashboard-card p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>At-Risk Alerts</span>
            <AlertTriangle className="w-4 h-4 text-rose-500" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-2">{activeAlerts}</div>
          <div className="text-[11px] text-slate-500 font-medium mt-1">Persistent disengagement</div>
        </div>

        <div className="dashboard-card p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Resolved Interventions</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-2">
            {resolvedCount} / {interventions.length}
          </div>
          <div className="text-[11px] text-slate-500 font-medium mt-1">Closed-loop recovery</div>
        </div>
      </div>

      {/* All Students Roster (Click any student to view their Supabase data) */}
      <div className={`dashboard-card p-6 ${mobileTab === "primary" ? "block" : "hidden"}`}>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Users className="w-4 h-4 text-violet-600" />
            All Students Roster ({allStudents.length})
          </h3>
          <span className="text-[11px] text-slate-500">Click a student to inspect their report</span>
        </div>

        <div className="grid md:grid-cols-12 gap-4 items-start">
          <div className="md:col-span-5 space-y-2">
            <input
              type="text"
              value={studentFilter}
              onChange={(e) => setStudentFilter(e.target.value)}
              placeholder="Filter students by name or ID..."
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-violet-500"
            />
            {(() => {
              const activeId = students[0]?.student_id;
              const sorted = [...allStudents].sort((a, b) =>
                a.student_id === activeId ? -1 : b.student_id === activeId ? 1 : 0
              );
              const q = studentFilter.trim().toLowerCase();
              const filtered = q
                ? sorted.filter(
                    (s) =>
                      (s.student_name || "").toLowerCase().includes(q) ||
                      (s.student_id || "").toLowerCase().includes(q)
                  )
                : sorted;
              const visible = showAllStudents || q ? filtered : filtered.slice(0, 3);
              return (
                <>
                  <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                    {visible.length === 0 ? (
                      <p className="text-xs text-slate-500 bg-slate-50 rounded-xl p-4 text-center">
                        No matching students found.
                      </p>
                    ) : (
                      visible.map((st) => {
                        const active = selectedStudentId === st.student_id;
                        const isLatest = st.student_id === activeId;
                        return (
                          <button
                            key={st.student_id}
                            type="button"
                            onClick={() => selectStudent(st.student_id)}
                            className={`w-full px-3.5 py-2.5 rounded-xl border text-left flex items-center justify-between gap-2 transition-all cursor-pointer ${
                              active
                                ? "border-violet-500 bg-violet-50 text-violet-900 shadow-xs"
                                : "border-slate-200 bg-white hover:border-violet-300 text-slate-800"
                            }`}
                          >
                            <span className="text-xs font-bold truncate">
                              {st.student_name}
                              {isLatest && (
                                <span className="ml-1.5 text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-emerald-100 text-emerald-700">
                                  Latest
                                </span>
                              )}
                            </span>
                            <span className="text-[10px] font-mono text-slate-500 shrink-0">{st.student_id}</span>
                          </button>
                        );
                      })
                    )}
                  </div>
                  {!q && filtered.length > 3 && (
                    <button
                      type="button"
                      onClick={() => setShowAllStudents((v) => !v)}
                      className="w-full btn-secondary text-xs py-1.5"
                    >
                      {showAllStudents ? "Show Less" : `View All (${filtered.length})`}
                    </button>
                  )}
                </>
              );
            })()}
          </div>

          <div className="md:col-span-7 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 min-h-44">
            {!selectedStudentId ? (
              <div className="h-36 flex items-center justify-center text-xs text-slate-500">
                Select any student from the list to view their Supabase telemetry &amp; progress.
              </div>
            ) : loadingReport ? (
              <div className="h-36 flex items-center justify-center text-xs text-slate-500">
                Loading student report...
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <h4 className="text-sm font-bold text-slate-900">{studentReport?.student_name}</h4>
                    <p className="text-[11px] text-slate-500">
                      ID: {studentReport?.student_id} • Profile: {studentReport?.diagnosis_profile || "ASD"}
                    </p>
                  </div>
                  <button
                    onClick={() => openScheduleForStudent(studentReport?.student_id)}
                    className="btn-secondary text-[11px] py-1.5"
                  >
                    <Calendar className="w-3.5 h-3.5 text-violet-600" />
                    Schedule 1-on-1
                  </button>
                </div>

                <div className="grid grid-cols-3 gap-2">
                  <div className="rounded-xl bg-white border border-slate-200 p-2.5 text-center">
                    <div className="text-[10px] text-slate-500">Avg Attention</div>
                    <div className="text-sm font-bold text-sky-700">{studentReport?.avg_attention_score ?? 0}%</div>
                  </div>
                  <div className="rounded-xl bg-white border border-slate-200 p-2.5 text-center">
                    <div className="text-[10px] text-slate-500">Avg Engagement</div>
                    <div className="text-sm font-bold text-violet-700">{studentReport?.avg_engagement_score ?? 0}%</div>
                  </div>
                  <div className="rounded-xl bg-white border border-slate-200 p-2.5 text-center">
                    <div className="text-[10px] text-slate-500">Frames Logged</div>
                    <div className="text-sm font-bold text-slate-900">{studentReport?.frames_analyzed ?? 0}</div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 text-xs pt-1">
                  <span className="text-slate-600">
                    Latest Emotion: <strong className="text-slate-900">{studentReport?.latest_emotion || "—"}</strong>
                  </span>
                  <span className="text-slate-600">
                    Gaze: <strong className="text-slate-900">{studentReport?.latest_gaze_state || "No telemetry yet"}</strong>
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Live Student Cards */}
      <div className={`dashboard-card p-6 ${mobileTab === "primary" ? "block" : "hidden"}`}>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Eye className="w-4 h-4 text-sky-600" />
            Live Classroom Grid
          </h3>
          <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">
            Green: Focused • Amber: Mild • Red: Intervention
          </span>
        </div>

        {students.length === 0 ? (
          <div className="rounded-xl bg-slate-50 border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
            No active learner sessions yet. Analyze a sample or start the webcam in the Student Portal.
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {students.map((st) => {
              const theme = CARD_STYLES[st.card_color] || CARD_STYLES.green;
              const isAck = acknowledgedIds.includes(st.student_id);
              return (
                <div
                  key={st.student_id}
                  className={`rounded-2xl border p-5 space-y-4 transition-all ${theme.wrapper}`}
                >
                  <div className="flex justify-between items-start gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className={`w-2.5 h-2.5 rounded-full ${theme.dot}`} />
                        <span className="font-bold text-slate-900 text-sm">{st.student_name}</span>
                      </div>
                      <div className="text-xs font-medium text-slate-600 mt-1">{st.status_label}</div>
                    </div>
                    <span className={`text-[10px] font-bold uppercase px-2.5 py-1 rounded-full border ${theme.badge}`}>
                      {theme.label}
                    </span>
                  </div>

                  <div className="space-y-2.5">
                    <div>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="text-slate-600 font-medium">Attention (AMA)</span>
                        <span className="font-bold text-slate-900">{st.attention_score}%</span>
                      </div>
                      <div className="h-1.5 bg-slate-200/70 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-sky-500 rounded-full transition-all"
                          style={{ width: `${Math.min(100, Math.max(0, st.attention_score || 0))}%` }}
                        />
                      </div>
                    </div>

                    <div>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="text-slate-600 font-medium">Engagement (EAA)</span>
                        <span className="font-bold text-slate-900">{st.engagement_score}%</span>
                      </div>
                      <div className="h-1.5 bg-slate-200/70 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-violet-600 rounded-full transition-all"
                          style={{ width: `${Math.min(100, Math.max(0, st.engagement_score || 0))}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-slate-200/60 text-xs gap-2">
                    <span className="font-semibold text-slate-700">
                      Emotion: <span className="text-indigo-700">{st.dominant_emotion}</span>
                    </span>
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                        st.is_looking_away
                          ? "bg-amber-50 text-amber-800 border-amber-200"
                          : "bg-emerald-50 text-emerald-700 border-emerald-200"
                      }`}
                    >
                      {st.gaze_state || "Focused on Screen"}
                    </span>
                  </div>

                  <div className="flex items-center gap-2 pt-1">
                    <button
                      onClick={() => openScheduleForStudent(st.student_id)}
                      className="flex-1 btn-secondary text-[11px] py-1.5"
                    >
                      <Calendar className="w-3.5 h-3.5 text-violet-600" />
                      Schedule 1-on-1
                    </button>
                    {(st.card_color === "red" || st.teacher_alert) && (
                      <button
                        onClick={() => setAcknowledgedIds((prev) => [...prev, st.student_id])}
                        disabled={isAck}
                        className="flex-1 btn-secondary text-[11px] py-1.5"
                      >
                        <Sparkles className="w-3.5 h-3.5 text-amber-500" />
                        {isAck ? "Ack'd" : "Acknowledge"}
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Live Telemetry Curve + Bar & Pie Analytics */}
      <div className={`grid lg:grid-cols-12 gap-6 ${mobileTab === "secondary" ? "grid" : "hidden"}`}>
        <div className="dashboard-card p-6 lg:col-span-6">
          <h3 className="text-sm font-bold text-slate-900 mb-4 flex items-center gap-2">
            <Activity className="w-4 h-4 text-violet-600" />
            Attention &amp; Engagement Line Chart
          </h3>
          <TelemetryChart series={series} />
        </div>

        {/* Bar Chart: Emotion Frequency */}
        <div className="dashboard-card p-6 lg:col-span-3 flex flex-col justify-between">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Emotion Bar Chart</h3>
          {(() => {
            const counts = { Happy: 0, Neutral: 0, Bored: 0, Confused: 0, Frustrated: 0 };
            series.forEach((p) => {
              if (p.emotion && counts[p.emotion] !== undefined) counts[p.emotion] += 1;
            });
            const maxVal = Math.max(1, ...Object.values(counts));
            const colors = {
              Happy: "bg-emerald-500",
              Neutral: "bg-sky-500",
              Bored: "bg-slate-400",
              Confused: "bg-amber-500",
              Frustrated: "bg-rose-500",
            };
            return (
              <div className="flex items-end justify-between gap-2 h-40 pt-4">
                {Object.entries(counts).map(([emo, val]) => (
                  <div key={emo} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end">
                    <span className="text-[10px] font-bold text-slate-600">{val}</span>
                    <div className="w-full bg-slate-100 rounded-t-lg h-28 flex items-end overflow-hidden">
                      <div
                        className={`w-full rounded-t-lg transition-all ${colors[emo]}`}
                        style={{ height: `${Math.round((val / maxVal) * 100)}%` }}
                      />
                    </div>
                    <span className="text-[10px] font-semibold text-slate-500 truncate w-full text-center">
                      {emo.slice(0, 4)}
                    </span>
                  </div>
                ))}
              </div>
            );
          })()}
        </div>

        {/* Pie / Donut Chart: Engagement Band Split */}
        <div className="dashboard-card p-6 lg:col-span-3 flex flex-col justify-between">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Engagement Pie Chart</h3>
          {(() => {
            const total = Math.max(1, series.length);
            const high = series.filter((p) => p.engagement >= 75).length;
            const med = series.filter((p) => p.engagement >= 50 && p.engagement < 75).length;
            const low = series.filter((p) => p.engagement < 50).length;
            const highPct = Math.round((high / total) * 100);
            const medPct = Math.round((med / total) * 100);
            const lowPct = Math.max(0, 100 - highPct - medPct);
            const bg =
              series.length === 0
                ? "conic-gradient(#e2e8f0 0% 100%)"
                : `conic-gradient(#10b981 0% ${highPct}%, #f59e0b ${highPct}% ${highPct + medPct}%, #f43f5e ${highPct + medPct}% 100%)`;
            return (
              <div className="flex flex-col items-center gap-3">
                <div
                  className="w-28 h-28 rounded-full flex items-center justify-center shadow-inner"
                  style={{ background: bg }}
                >
                  <div className="w-16 h-16 rounded-full bg-white flex flex-col items-center justify-center">
                    <span className="text-xs font-bold text-slate-900">{series.length}</span>
                    <span className="text-[9px] text-slate-400">frames</span>
                  </div>
                </div>
                <div className="flex items-center justify-center gap-3 text-[10px] font-semibold text-slate-600">
                  <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-emerald-500" />High {highPct}%</span>
                  <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-amber-500" />Med {medPct}%</span>
                  <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-rose-500" />Low {lowPct}%</span>
                </div>
              </div>
            );
          })()}
        </div>
      </div>

      {/* Scheduled Classes & Meetings */}
      <div className={`dashboard-card p-6 ${mobileTab === "tertiary" ? "block" : "hidden"}`}>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Calendar className="w-4 h-4 text-violet-600" />
            Scheduled Classes &amp; Meetings ({schedules.length})
          </h3>
          <button onClick={() => openScheduleForStudent("all")} className="btn-secondary text-xs py-1.5">
            <Plus className="w-3.5 h-3.5" /> New
          </button>
        </div>
        {schedules.length === 0 ? (
          <p className="text-xs text-slate-500 bg-slate-50 rounded-xl p-4 text-center">
            No upcoming classes scheduled. Click &ldquo;Schedule Class / Meeting&rdquo; above.
          </p>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {schedules.map((m) => (
              <div key={m.id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-4 space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-violet-100 text-violet-700">
                    {m.meeting_type}
                  </span>
                  <button
                    onClick={() => handleDeleteSchedule(m.id)}
                    title="Delete schedule"
                    className="text-slate-400 hover:text-rose-600 cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
                <div className="text-sm font-bold text-slate-900">{m.title}</div>
                <div className="text-xs text-slate-600 font-medium">For: {m.target_label}</div>
                <div className="text-[11px] text-slate-500">
                  {m.scheduled_for.replace("T", " • ")}
                  {m.ends_at ? ` → ${m.ends_at.replace("T", " • ")}` : ""}
                </div>
                {m.notes && <p className="text-[11px] text-slate-500 italic">{m.notes}</p>}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Intervention History Table */}
      <div className={`dashboard-card p-6 ${mobileTab === "tertiary" ? "block" : "hidden"}`}>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <ClipboardList className="w-4 h-4 text-slate-600" />
            Intervention Audit Log
          </h3>
          <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl">
            {["ALL", "ACTIVE", "RESOLVED", "ESCALATED"].map((f) => (
              <button
                key={f}
                onClick={() => setStatusFilter(f)}
                className={`px-3 py-1 rounded-lg text-[11px] font-semibold transition-all cursor-pointer ${
                  statusFilter === f
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {f}
              </button>
            ))}
          </div>
        </div>

        {filteredInterventions.length === 0 ? (
          <p className="text-xs text-slate-500 bg-slate-50 border border-slate-100 rounded-xl p-6 text-center">
            No matching interventions recorded in this session yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="text-slate-500 border-b border-slate-200 bg-slate-50/60">
                <tr>
                  <th className="py-3 px-3 text-left font-semibold rounded-tl-lg">ID</th>
                  <th className="py-3 px-3 text-left font-semibold">Intervention Type</th>
                  <th className="py-3 px-3 text-left font-semibold">Trigger Emotion</th>
                  <th className="py-3 px-3 text-left font-semibold">Engagement</th>
                  <th className="py-3 px-3 text-left font-semibold rounded-tr-lg">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredInterventions.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-3 font-mono text-slate-600">{row.id}</td>
                    <td className="py-3 px-3 font-semibold text-slate-900">{row.type}</td>
                    <td className="py-3 px-3 text-slate-700">{row.trigger_emotion}</td>
                    <td className="py-3 px-3 font-semibold text-slate-800">{row.trigger_engagement}%</td>
                    <td className="py-3 px-3">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                          row.status === "RESOLVED"
                            ? "bg-emerald-100 text-emerald-700"
                            : row.status === "ESCALATED"
                            ? "bg-rose-100 text-rose-700"
                            : "bg-blue-100 text-blue-700"
                        }`}
                      >
                        {row.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
