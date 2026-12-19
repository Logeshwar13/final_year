import React, { useEffect, useState } from "react";
import { BookOpen, FileText, Lock, Mail, Search, ShieldCheck, User, UserPlus, Users } from "lucide-react";
import InteractivePuppy from "./InteractivePuppy.jsx";

const ROLES = [
  { id: "student", label: "Student", icon: BookOpen },
  { id: "teacher", label: "Teacher", icon: Users },
  { id: "parent", label: "Parent", icon: FileText },
];

export default function LoginScreen({ onLogin }) {
  const [mode, setMode] = useState("login"); // "login" | "signup"
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("student");
  const [studentId, setStudentId] = useState("");
  const [studentQuery, setStudentQuery] = useState("");
  const [studentsList, setStudentsList] = useState([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [hideEyes, setHideEyes] = useState(false);

  useEffect(() => {
    if (mode === "signup" && role === "parent") {
      fetch("/api/students")
        .then((r) => r.json())
        .then((d) => setStudentsList(d.students || []))
        .catch(() => {});
    }
  }, [mode, role]);

  const filteredStudents = studentsList.filter((s) => {
    const q = studentQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      (s.student_name || "").toLowerCase().includes(q) ||
      (s.student_id || "").toLowerCase().includes(q)
    );
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const endpoint = mode === "signup" ? "/api/auth/signup" : "/api/auth/login";
      const payload =
        mode === "signup"
          ? {
              full_name: fullName,
              email,
              password,
              role,
              student_id: role === "parent" && studentId.trim() ? studentId.trim() : null,
            }
          : { email, password };

      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Authentication failed");
      }
      const userData = await res.json();
      onLogin(userData);
    } catch (err) {
      setError(err.message || "Could not connect to server.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen bg-gradient-to-b from-sky-50 via-white to-emerald-50 flex flex-col items-center justify-center p-4 sm:p-6 overflow-hidden">
      {/* Animated Grass Valley Footer */}
      <div className="grass-valley-footer">
        <svg className="valley-hills" viewBox="0 0 1440 220" preserveAspectRatio="none">
          <path fill="#7cb342" d="M0,110 C320,190 520,30 920,110 C1180,160 1320,80 1440,100 L1440,220 L0,220 Z" />
          <path fill="#558b2f" d="M0,145 C400,60 750,210 1150,120 C1300,85 1390,130 1440,140 L1440,220 L0,220 Z" />
          <path fill="#33691e" d="M0,175 C360,215 720,135 1080,175 C1260,195 1380,165 1440,170 L1440,220 L0,220 Z" />
        </svg>
        <svg className="grass-blades" viewBox="0 0 1440 120" preserveAspectRatio="none">
          <g className="sway-slow" fill="#689f38">
            <path d="M40,120 Q45,50 25,20 Q55,55 52,120 Z" />
            <path d="M180,120 Q175,40 195,10 Q188,50 192,120 Z" />
            <path d="M420,120 Q425,45 405,15 Q435,50 432,120 Z" />
            <path d="M760,120 Q755,35 775,5 Q768,45 772,120 Z" />
            <path d="M1080,120 Q1085,50 1065,18 Q1095,55 1092,120 Z" />
            <path d="M1320,120 Q1315,40 1335,12 Q1328,50 1332,120 Z" />
          </g>
          <g className="sway-fast" fill="#8bc34a">
            <path d="M90,120 Q85,60 105,30 Q95,65 100,120 Z" />
            <path d="M310,120 Q315,55 295,25 Q325,60 320,120 Z" />
            <path d="M590,120 Q585,50 605,20 Q595,55 600,120 Z" />
            <path d="M910,120 Q915,60 895,28 Q925,65 920,120 Z" />
            <path d="M1210,120 Q1205,50 1225,22 Q1215,55 1220,120 Z" />
          </g>
        </svg>
      </div>

      <div className="relative z-10 w-full max-w-md animate-fade-in">
        {/* Cursor-Tracking Animated Puppy */}
        <InteractivePuppy hideEyes={hideEyes} />

        {/* Auth Card */}
        <div className="dashboard-card p-6 sm:p-7 pt-8 space-y-5 shadow-xl border-slate-200/90">
          <div className="text-center space-y-1">
            <h1 className="text-2xl font-bold text-slate-900">
              Welcome back, <span className="gradient-text">friend</span>.
            </h1>
            <p className="text-xs text-slate-500 font-medium">
              FocusLearn • {mode === "login" ? "Sign in to continue" : "Create your account"}
            </p>
          </div>
          {/* Sign In / Sign Up Switcher */}
          <div className="grid grid-cols-2 gap-1.5 bg-slate-100 p-1 rounded-xl">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError("");
              }}
              className={`py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                mode === "login" ? "bg-white text-slate-900 shadow-xs" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("signup");
                setError("");
              }}
              className={`py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                mode === "signup" ? "bg-white text-slate-900 shadow-xs" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "signup" && (
              <>
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-700 block">Role</label>
                  <div className="grid grid-cols-3 gap-2">
                    {ROLES.map((r) => {
                      const Icon = r.icon;
                      const active = role === r.id;
                      return (
                        <button
                          key={r.id}
                          type="button"
                          onClick={() => setRole(r.id)}
                          className={`py-2.5 px-2 rounded-xl border text-xs font-semibold flex flex-col items-center gap-1 transition-all cursor-pointer ${
                            active
                              ? "border-blue-500 bg-blue-50 text-blue-700"
                              : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                          }`}
                        >
                          <Icon className="w-4 h-4" />
                          {r.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-700 block">Full Name</label>
                  <div className="relative">
                    <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Enter your full name"
                      className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                </div>
              </>
            )}

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 block">Email Address</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 block">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onFocus={() => setHideEyes(true)}
                  onBlur={() => setHideEyes(false)}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === "signup" ? "At least 6 characters" : "••••••••"}
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>

            {mode === "signup" && role === "parent" && (
              <div className="space-y-1.5 relative">
                <label className="text-xs font-semibold text-slate-700 block">
                  Search &amp; Link Student <span className="text-slate-400 font-normal">(Optional)</span>
                </label>
                <div className="relative">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={studentQuery}
                    onFocus={() => setShowDropdown(true)}
                    onChange={(e) => {
                      setStudentQuery(e.target.value);
                      setStudentId(e.target.value);
                      setShowDropdown(true);
                    }}
                    placeholder="Type student name or ID..."
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  />
                </div>
                {showDropdown && filteredStudents.length > 0 && (
                  <div className="absolute z-30 left-0 right-0 mt-1 max-h-44 overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-lg divide-y divide-slate-100">
                    {filteredStudents.map((s) => (
                      <button
                        key={s.student_id}
                        type="button"
                        onClick={() => {
                          setStudentId(s.student_id);
                          setStudentQuery(`${s.student_name} (${s.student_id})`);
                          setShowDropdown(false);
                        }}
                        className="w-full px-3.5 py-2.5 text-left hover:bg-blue-50/70 flex items-center justify-between gap-2 cursor-pointer"
                      >
                        <span className="text-xs font-semibold text-slate-900">{s.student_name}</span>
                        <span className="text-[11px] font-mono text-slate-500">{s.student_id}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {error && (
              <div className="text-xs font-medium text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-3.5 py-2.5">
                {error}
              </div>
            )}

            <button type="submit" disabled={loading} className="w-full btn-primary py-3 text-sm">
              {mode === "signup" ? <UserPlus className="w-4 h-4" /> : <ShieldCheck className="w-4 h-4" />}
              {loading
                ? mode === "signup"
                  ? "Creating Account..."
                  : "Signing In..."
                : mode === "signup"
                ? "Create Account"
                : "Sign In"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
