import React from "react";
import {
  Award,
  Calendar,
  CheckCircle2,
  Flame,
  Heart,
  Printer,
  RefreshCw,
  Sparkles,
  TrendingUp,
} from "lucide-react";

const EMOTION_BAR_STYLES = {
  Happy: "bg-emerald-500",
  Neutral: "bg-sky-500",
  Confused: "bg-amber-500",
  Bored: "bg-slate-400",
  Frustrated: "bg-rose-500",
};

export default function ParentDashboard({ parentData, onRefresh, mobileTab = "primary" }) {
  const avgAtt = parentData?.avg_attention_score ?? 0;
  const avgEng = parentData?.avg_engagement_score ?? 0;
  const intvCount = parentData?.interventions_triggered ?? 0;
  const recoveryPct = parentData?.recovery_rate_pct ?? 100;
  const frames = parentData?.frames_analyzed ?? 0;
  const durationSec = parentData?.session_duration_sec ?? 0;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="dashboard-card p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full mb-2">
            <Calendar className="w-3 h-3" /> Weekly Learner Digest & IEP Report
          </div>
          <h2 className="text-2xl font-bold text-slate-900">
            {parentData?.student_name || "Aarav (ASD Demo)"} — Progress Summary
          </h2>
          <p className="text-xs text-slate-600 mt-1">
            Frames Analyzed: <strong>{frames}</strong> • Active Session Duration:{" "}
            <strong>{Math.round(durationSec)}s</strong>
          </p>
        </div>

        <div className="no-print flex items-center gap-2.5">
          <button onClick={onRefresh} className="btn-secondary">
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
          <button
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 text-white text-xs font-semibold shadow-sm hover:shadow-md hover:from-emerald-700 hover:to-teal-700 transition-all cursor-pointer"
          >
            <Printer className="w-4 h-4" />
            Export IEP PDF
          </button>
        </div>
      </div>

      {/* 4 Summary Stat Cards (Static Tailwind classes for Tailwind v4) */}
      <div className={`grid grid-cols-2 lg:grid-cols-4 gap-4 ${mobileTab === "primary" ? "grid" : "hidden"}`}>
        <div className="rounded-2xl bg-gradient-to-br from-sky-50 to-white border border-sky-200 p-5 shadow-sm">
          <div className="text-xs font-semibold text-sky-700">Avg Attention Score</div>
          <div className="text-3xl font-bold text-sky-950 mt-2">{avgAtt}%</div>
          <div className="text-[11px] text-sky-600 mt-1">Eye gaze & head posture</div>
        </div>

        <div className="rounded-2xl bg-gradient-to-br from-violet-50 to-white border border-violet-200 p-5 shadow-sm">
          <div className="text-xs font-semibold text-violet-700">Avg Engagement</div>
          <div className="text-3xl font-bold text-violet-950 mt-2">{avgEng}%</div>
          <div className="text-[11px] text-violet-600 mt-1">DTransformer composite</div>
        </div>

        <div className="rounded-2xl bg-gradient-to-br from-amber-50 to-white border border-amber-200 p-5 shadow-sm">
          <div className="text-xs font-semibold text-amber-700">Adaptive Supports</div>
          <div className="text-3xl font-bold text-amber-950 mt-2">{intvCount}</div>
          <div className="text-[11px] text-amber-600 mt-1">Gentle micro-interventions</div>
        </div>

        <div className="rounded-2xl bg-gradient-to-br from-emerald-50 to-white border border-emerald-200 p-5 shadow-sm">
          <div className="text-xs font-semibold text-emerald-700">Recovery Rate</div>
          <div className="text-3xl font-bold text-emerald-950 mt-2">{recoveryPct}%</div>
          <div className="text-[11px] text-emerald-600 mt-1">Post-support focus return</div>
        </div>
      </div>

      {/* Gamification & Milestones Row */}
      <div className={`grid md:grid-cols-3 gap-4 ${mobileTab === "primary" ? "grid" : "hidden"}`}>
        <div className="dashboard-card p-5 flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-orange-100 text-orange-600 flex items-center justify-center shrink-0">
            <Flame className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs font-semibold text-slate-500">Learning Streak</div>
            <div className="text-lg font-bold text-slate-900">Active Session</div>
            <div className="text-[11px] text-slate-500">Consistent daily calm focus</div>
          </div>
        </div>

        <div className="dashboard-card p-5 flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-indigo-100 text-indigo-600 flex items-center justify-center shrink-0">
            <Award className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs font-semibold text-slate-500">Milestones Earned</div>
            <div className="text-lg font-bold text-slate-900">
              {frames > 0 ? "Visual Explorer ★" : "Ready to Begin"}
            </div>
            <div className="text-[11px] text-slate-500">Positive reinforcement unlocked</div>
          </div>
        </div>

        <div className="dashboard-card p-5 flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-emerald-100 text-emerald-600 flex items-center justify-center shrink-0">
            <TrendingUp className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs font-semibold text-slate-500">Optimal Focus Window</div>
            <div className="text-lg font-bold text-slate-900">15 – 20 mins</div>
            <div className="text-[11px] text-slate-500">Recommended sensory pacing</div>
          </div>
        </div>
      </div>

      {/* Emotion Distribution & Home Recommendations */}
      <div className="grid md:grid-cols-2 gap-6">
        <div className={`dashboard-card p-6 space-y-4 ${mobileTab === "secondary" ? "block" : "hidden"}`}>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Heart className="w-4 h-4 text-rose-500" />
            Emotional State Distribution
          </h3>
          {Object.entries(parentData?.emotion_distribution_pct || {}).length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center bg-slate-50 rounded-xl">
              No emotion telemetry recorded yet.
            </p>
          ) : (
            <div className="space-y-3">
              {Object.entries(parentData.emotion_distribution_pct).map(([emo, pct]) => (
                <div key={emo} className="space-y-1.5">
                  <div className="flex justify-between text-xs">
                    <span className="font-semibold text-slate-700">{emo}</span>
                    <span className="font-bold text-slate-900">{pct}%</span>
                  </div>
                  <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${
                        EMOTION_BAR_STYLES[emo] || "bg-indigo-500"
                      }`}
                      style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className={`dashboard-card p-6 space-y-4 ${mobileTab === "tertiary" ? "block" : "hidden"}`}>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-amber-500" />
            Personalized Home & IEP Recommendations
          </h3>
          <ul className="space-y-2.5">
            {(parentData?.recommendations || [
              "Start a short visual lesson in the Student Portal to generate personalized IEP recommendations.",
            ]).map((rec, i) => (
              <li
                key={i}
                className="flex items-start gap-2.5 text-xs text-slate-700 bg-slate-50 border border-slate-200/80 rounded-xl p-3.5 leading-relaxed"
              >
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                <span>{rec}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
