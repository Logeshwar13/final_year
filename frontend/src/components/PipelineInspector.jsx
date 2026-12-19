import React from "react";
import { Activity, Brain, Eye, ShieldAlert, Smile } from "lucide-react";

const EMOTION_COLORS = {
  Happy: "bg-emerald-500",
  Neutral: "bg-sky-500",
  Confused: "bg-amber-500",
  Bored: "bg-slate-400",
  Frustrated: "bg-rose-500",
};

const BAND_BADGE = {
  High: "bg-emerald-100 text-emerald-800 border-emerald-200",
  Medium: "bg-amber-100 text-amber-800 border-amber-200",
  Low: "bg-rose-100 text-rose-800 border-rose-200",
};

export default function PipelineInspector({
  result,
  previewImageUrl,
  activeVideoUrl,
  videoRef,
  sampleVideoRef,
  isWebcamMode,
}) {
  const att = result?.attention;
  const emo = result?.emotion;
  const eng = result?.engagement;
  const intv = result?.intervention;
  const hasActiveSensor = Boolean(isWebcamMode || activeVideoUrl || previewImageUrl);
  const activeResult = hasActiveSensor ? result : null;

  return (
    <div className="space-y-4">
      {/* Visual Sensor Preview with Live Bounding Box */}
      <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Ephemeral Sensor Feed (RAM-Only)
          </span>
          {result && (
            <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
              {result.pipeline_latency_ms} ms total
            </span>
          )}
        </div>

        <div className="relative w-full aspect-square max-h-60 bg-slate-900 rounded-xl overflow-hidden flex items-center justify-center">
          {isWebcamMode ? (
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className="w-full h-full object-cover"
            />
          ) : activeVideoUrl ? (
            <video
              ref={sampleVideoRef}
              src={activeVideoUrl}
              autoPlay
              loop
              controls
              playsInline
              muted
              className="w-full h-full object-contain"
            />
          ) : previewImageUrl ? (
            <img
              src={previewImageUrl}
              alt="Selected sample"
              className="w-full h-full object-contain"
            />
          ) : (
            <span className="text-xs text-slate-400">Select a sample, video, or start webcam</span>
          )}
        </div>

          {activeResult && att?.face_detected && (
          <div className="mt-2.5 flex items-center justify-between gap-2 bg-slate-900 text-white text-[11px] px-3 py-2 rounded-xl">
            <span
              className={`font-semibold px-2 py-0.5 rounded-md ${
                att.is_looking_away ? "bg-amber-400 text-slate-950" : "bg-emerald-400 text-slate-950"
              }`}
            >
              {att.gaze_state || "Focused on Screen"}
            </span>
            <span className="text-slate-200 font-medium">
              {att.used_fallback_5pt ? "5pt Fallback" : "478pt Mesh"} • EAR {att.ear?.toFixed(3)} • Yaw {att.yaw?.toFixed(1)}°
            </span>
          </div>
        )}
        {activeResult && !att?.face_detected && (
          <div className="mt-2.5 bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold px-3 py-2 rounded-xl text-center">
            No face detected / occluded
          </div>
        )}
      </div>

      {!activeResult ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 text-center text-sm text-slate-500">
          Sensor Idle — Start Webcam, play a video, or click a sample to view live 4-agent telemetry.
        </div>
      ) : (
        <>
          {/* Agent 1: AMA */}
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                <Eye className="w-3.5 h-3.5 text-sky-600" /> Agent 1: Attention (AMA)
              </span>
              <div className="flex items-center gap-2">
                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                    att.is_looking_away
                      ? "bg-amber-50 text-amber-800 border-amber-200"
                      : "bg-emerald-50 text-emerald-700 border-emerald-200"
                  }`}
                >
                  {att.gaze_state || "Focused on Screen"}
                </span>
                <span className="text-sm font-bold text-slate-900">
                  {att.attention_score.toFixed(1)} / 100
                </span>
              </div>
            </div>
            <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-sky-500 transition-all"
                style={{ width: `${Math.min(100, Math.max(0, att.attention_score))}%` }}
              />
            </div>
            <div className="grid grid-cols-3 gap-2 text-[11px] text-slate-600 pt-1">
              <div className="bg-slate-50 rounded-lg p-1.5 text-center">
                <div className="text-slate-400">Ocular</div>
                <div className="font-semibold text-slate-800">{att.ocular_score.toFixed(0)}</div>
              </div>
              <div className="bg-slate-50 rounded-lg p-1.5 text-center">
                <div className="text-slate-400">Pose</div>
                <div className="font-semibold text-slate-800">{att.pose_score.toFixed(0)}</div>
              </div>
              <div className="bg-slate-50 rounded-lg p-1.5 text-center">
                <div className="text-slate-400">Calibrated</div>
                <div className="font-semibold text-slate-800">{result.is_calibrated ? "YES" : "NO"}</div>
              </div>
            </div>
          </div>

          {/* Agent 2: AEA */}
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                <Smile className="w-3.5 h-3.5 text-emerald-600" /> Agent 2: ASD Emotion (AEA)
              </span>
              <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-800">
                {emo.pedagogical_state} ({(emo.confidence * 100).toFixed(0)}%)
              </span>
            </div>
            <div className="space-y-1.5">
              {Object.entries(emo.pedagogical_probs || {}).map(([state, prob]) => (
                <div key={state} className="flex items-center gap-2 text-xs">
                  <span className="w-20 text-slate-600 font-medium">{state}</span>
                  <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className={`h-full ${EMOTION_COLORS[state] || "bg-indigo-500"} transition-all`}
                      style={{ width: `${Math.round(prob * 100)}%` }}
                    />
                  </div>
                  <span className="w-9 text-right text-slate-500">{Math.round(prob * 100)}%</span>
                </div>
              ))}
            </div>
            <p className="text-[11px] text-slate-400">
              Raw ASD class: <strong className="text-slate-600">{emo.dominant_raw_emotion}</strong> • Mode: {result.emotion_mode}
            </p>
          </div>

          {/* Agent 3: EAA */}
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                <Brain className="w-3.5 h-3.5 text-indigo-600" /> Agent 3: Engagement (EAA)
              </span>
              <span className={`text-xs font-bold px-2.5 py-0.5 rounded-full border ${BAND_BADGE[eng.engagement_band] || ""}`}>
                {eng.engagement_score.toFixed(1)} • {eng.engagement_band}
              </span>
            </div>
            <p className="text-xs text-slate-700 leading-relaxed">{eng.reason}</p>
            <div className="grid grid-cols-3 gap-2 text-[11px] text-slate-600">
              <div className="bg-slate-50 rounded-lg p-1.5 text-center">
                <div className="text-slate-400">Attention</div>
                <div className="font-semibold">{eng.attention_component.toFixed(0)}</div>
              </div>
              <div className="bg-slate-50 rounded-lg p-1.5 text-center">
                <div className="text-slate-400">Affect</div>
                <div className="font-semibold">{eng.affect_component.toFixed(0)}</div>
              </div>
              <div className="bg-slate-50 rounded-lg p-1.5 text-center">
                <div className="text-slate-400">DTransformer</div>
                <div className="font-semibold">{eng.dtransformer_score.toFixed(0)}</div>
              </div>
            </div>
          </div>

          {/* Agent 4: IDA */}
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                {intv.triggered ? (
                  <ShieldAlert className="w-3.5 h-3.5 text-rose-600" />
                ) : (
                  <Activity className="w-3.5 h-3.5 text-teal-600" />
                )}
                Agent 4: Decision (IDA)
              </span>
              <span className="text-xs font-bold text-slate-800">{intv.intervention_type}</span>
            </div>
            <p className="text-xs text-slate-600">{intv.trigger_reason}</p>
          </div>
        </>
      )}
    </div>
  );
}
