import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import confetti from "canvas-confetti";
import { CheckCircle2, Heart, Play, Sparkles, Volume2, VolumeX, Wind } from "lucide-react";
import { CartoonBadge, CartoonOwl, CartoonTurtle, JitterMotionTrack } from "./CartoonStickers.jsx";

function ShapeIcon({ symbol, color = "#4f46e5" }) {
  if (symbol === "triangle") {
    return (
      <svg viewBox="0 0 80 80" className="w-16 h-16 mx-auto">
        <polygon points="40,10 70,68 10,68" fill={color} opacity="0.88" />
      </svg>
    );
  }
  if (symbol === "square") {
    return (
      <svg viewBox="0 0 80 80" className="w-16 h-16 mx-auto">
        <rect x="14" y="14" width="52" height="52" rx="6" fill={color} opacity="0.88" />
      </svg>
    );
  }
  if (symbol === "circle") {
    return (
      <svg viewBox="0 0 80 80" className="w-16 h-16 mx-auto">
        <circle cx="40" cy="40" r="28" fill={color} opacity="0.88" />
      </svg>
    );
  }
  const count = symbol === "apple_5" ? 5 : symbol === "apple_3" ? 3 : 1;
  return (
    <div className="flex items-center justify-center gap-1.5 h-16">
      {Array.from({ length: count }).map((_, i) => (
        <span
          key={i}
          className="inline-block w-6 h-6 rounded-full border-2 border-emerald-700/40"
          style={{ backgroundColor: color }}
        />
      ))}
    </div>
  );
}

function CalmMiniGame({ content, onFinish }) {
  const target = content?.target || "circle";
  const initialTiles =
    target === "star"
      ? [
          { id: 1, kind: "star", color: "bg-teal-500", matched: false },
          { id: 2, kind: "square", color: "bg-slate-400", matched: false },
          { id: 3, kind: "star", color: "bg-sky-500", matched: false },
          { id: 4, kind: "circle", color: "bg-amber-400", matched: false },
          { id: 5, kind: "star", color: "bg-emerald-500", matched: false },
          { id: 6, kind: "square", color: "bg-indigo-300", matched: false },
        ]
      : [
          { id: 1, kind: "circle", color: "bg-indigo-500", matched: false },
          { id: 2, kind: "square", color: "bg-slate-400", matched: false },
          { id: 3, kind: "circle", color: "bg-teal-500", matched: false },
          { id: 4, kind: "triangle", color: "bg-amber-500", matched: false },
          { id: 5, kind: "circle", color: "bg-sky-500", matched: false },
          { id: 6, kind: "square", color: "bg-rose-300", matched: false },
        ];

  const [tiles, setTiles] = useState(initialTiles);
  const [hint, setHint] = useState(content?.prompt || "Tap the matching shapes gently.");

  const targetCount = tiles.filter((t) => t.kind === target).length;
  const matchedCount = tiles.filter((t) => t.kind === target && t.matched).length;
  const completed = matchedCount === targetCount;

  const handleTap = (tile) => {
    if (tile.kind === target) {
      setTiles((prev) => prev.map((t) => (t.id === tile.id ? { ...t, matched: true } : t)));
      setHint("Nice gentle focus! Keep going.");
      confetti({ particleCount: 24, spread: 50, origin: { y: 0.7 } });
    } else {
      setHint(`That's a ${tile.kind}—look for the ${target}s.`);
    }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-700 font-medium bg-indigo-50 border border-indigo-100 rounded-xl px-4 py-2.5">
        {hint} ({matchedCount}/{targetCount} found)
      </p>
      <div className="grid grid-cols-3 gap-3">
        {tiles.map((t) => (
          <button
            key={t.id}
            onClick={() => handleTap(t)}
            disabled={t.matched}
            className={`h-24 rounded-2xl border-2 flex items-center justify-center transition-all ${
              t.matched
                ? "border-emerald-400 bg-emerald-50 opacity-75"
                : "border-slate-200 bg-white hover:border-indigo-300 shadow-sm cursor-pointer"
            }`}
          >
            {t.kind === "circle" && <div className={`w-11 h-11 rounded-full ${t.color}`} />}
            {t.kind === "square" && <div className={`w-10 h-10 rounded-lg ${t.color}`} />}
            {t.kind === "triangle" && (
              <div className="w-0 h-0 border-l-[22px] border-r-[22px] border-b-[38px] border-l-transparent border-r-transparent border-b-amber-500" />
            )}
            {t.kind === "star" && <Sparkles className="w-10 h-10 text-teal-600" />}
          </button>
        ))}
      </div>
      {completed && (
        <div className="flex items-center justify-between bg-emerald-50 border border-emerald-200 rounded-xl p-3">
          <span className="text-sm font-semibold text-emerald-800 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" /> Great job! Ready to return to the lesson?
          </span>
          <button
            onClick={() => onFinish(78)}
            className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 cursor-pointer"
          >
            Resume Lesson
          </button>
        </div>
      )}
    </div>
  );
}

export default function InterventionModal({ intervention, onComplete }) {
  const [storyBeat, setStoryBeat] = useState(0);
  const [audioOn, setAudioOn] = useState(false);
  const [breathPhase, setBreathPhase] = useState("Breathe In Gently...");

  useEffect(() => {
    setStoryBeat(0);
    if (intervention?.intervention_type === "CALMING_PAUSE" || intervention?.intervention_type === "SENSORY_BREAK") {
      const phases = ["Breathe In Gently (4s)...", "Hold Softly...", "Breathe Out Slowly (4s)..."];
      let idx = 0;
      const timer = setInterval(() => {
        idx = (idx + 1) % phases.length;
        setBreathPhase(phases[idx]);
      }, 2700);
      return () => clearInterval(timer);
    }
    return undefined;
  }, [intervention?.intervention_id, intervention?.intervention_type]);

  if (!intervention || !intervention.triggered) return null;

  const type = intervention.intervention_type;
  const speak = (text) => {
    if (!audioOn || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 0.88;
    window.speechSynthesis.speak(u);
  };

  return (
    <div className="rounded-2xl border-2 border-indigo-200 bg-gradient-to-br from-slate-50 via-indigo-50/50 to-teal-50/40 p-5 shadow-md space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider px-2.5 py-1 rounded-full bg-indigo-100 text-indigo-800">
            Agent 4 (IDA) • {type.replaceAll("_", " ")}
          </span>
          <h3 className="text-lg font-bold text-slate-900 mt-2">{intervention.title}</h3>
          <p className="text-sm text-slate-600">{intervention.message}</p>
        </div>
        <button
          onClick={() => onComplete(78)}
          className="px-3.5 py-2 rounded-xl bg-white border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-100 cursor-pointer"
        >
          I Feel Ready — Resume
        </button>
      </div>

      {/* 1. CALMING_PAUSE / SENSORY_BREAK */}
      {(type === "CALMING_PAUSE" || type === "SENSORY_BREAK") && (
        <div className="bg-white/90 border border-teal-200 rounded-2xl p-6 text-center space-y-4">
          <div className="flex items-center justify-center gap-5">
            <CartoonTurtle size={64} />
            <div className="w-32 h-32 rounded-full bg-gradient-to-tr from-teal-200 to-sky-200 border-4 border-teal-400/50 flex flex-col items-center justify-center animate-gentle-breathe shadow-inner">
              <Wind className="w-7 h-7 text-teal-800 mb-1" />
              <span className="text-xs font-semibold text-teal-900 px-2">Calm</span>
            </div>
            <CartoonBadge kind="star" size={44} />
          </div>
          <p className="text-base font-semibold text-teal-900">{breathPhase}</p>
          <p className="text-sm text-slate-600 flex items-center justify-center gap-1.5">
            <Heart className="w-4 h-4 text-rose-400" /> {intervention.content?.praise}
          </p>
        </div>
      )}

      {/* 2. SIMPLIFIED_VISUAL_EXPLANATION (Interactive PECS Cards) */}
      {type === "SIMPLIFIED_VISUAL_EXPLANATION" && (
        <div className="grid sm:grid-cols-3 gap-3">
          {(intervention.content?.cards || []).map((card) => (
            <motion.button
              key={card.step}
              type="button"
              whileHover={{ y: -4, scale: 1.02 }}
              whileTap={{ scale: 0.97 }}
              onClick={() => speak(`${card.title}. ${card.caption}`)}
              className="bg-white border-2 border-slate-200 hover:border-indigo-400 hover:shadow-md rounded-2xl p-4 text-center space-y-2 transition-colors cursor-pointer group"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded-full">
                  Step {card.step}
                </span>
                <CartoonBadge kind="star" size={24} />
              </div>
              <ShapeIcon symbol={card.symbol} color={card.color} />
              <h4 className="font-bold text-slate-900 text-sm">{card.title}</h4>
              <p className="text-xs text-slate-600 leading-relaxed">{card.caption}</p>
            </motion.button>
          ))}
        </div>
      )}

      {/* 3. INTERACTIVE_ANIMATION */}
      {type === "INTERACTIVE_ANIMATION" && (
        <div className="bg-white border border-amber-200 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-bold text-amber-800 flex items-center gap-2">
              <Play className="w-4 h-4" /> {intervention.content?.character || "Story Guide"}
            </span>
            <button
              onClick={() => setAudioOn((v) => !v)}
              className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer"
            >
              {audioOn ? <Volume2 className="w-3.5 h-3.5 text-teal-600" /> : <VolumeX className="w-3.5 h-3.5 text-slate-400" />}
              {audioOn ? "Voice On" : "Voice Off (Quiet Mode)"}
            </button>
          </div>
          <JitterMotionTrack
            step={storyBeat}
            total={(intervention.content?.script || []).length || 3}
            label={intervention.content?.character || "Leo the Owl"}
          />
          <motion.div
            key={storyBeat}
            initial={{ opacity: 0, x: 16 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ type: "spring", stiffness: 240, damping: 20 }}
            className="bg-amber-50/70 rounded-xl p-4 text-slate-800 font-medium text-base flex items-center justify-between gap-3"
          >
            <span>{(intervention.content?.script || [])[storyBeat] || ""}</span>
            <CartoonOwl size={44} />
          </motion.div>
          <div className="flex justify-between items-center">
            <span className="text-xs text-slate-500">
              Beat {storyBeat + 1} of {(intervention.content?.script || []).length}
            </span>
            <button
              onClick={() => {
                const script = intervention.content?.script || [];
                const next = storyBeat + 1;
                if (next < script.length) {
                  setStoryBeat(next);
                  speak(script[next]);
                } else {
                  onComplete(75);
                }
              }}
              className="px-4 py-2 rounded-xl bg-amber-500 text-white text-xs font-semibold hover:bg-amber-600 cursor-pointer"
            >
              {storyBeat + 1 < (intervention.content?.script || []).length ? "Next Story Card" : "Finish & Resume"}
            </button>
          </div>
        </div>
      )}

      {/* 4. EDUCATIONAL_MINI_GAME */}
      {type === "EDUCATIONAL_MINI_GAME" && (
        <CalmMiniGame content={intervention.content} onFinish={onComplete} />
      )}
    </div>
  );
}
