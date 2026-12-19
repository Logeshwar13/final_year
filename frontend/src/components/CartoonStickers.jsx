import React from "react";
import { motion } from "framer-motion";

/**
 * Rich animated SVG cartoon Owl (no emojis) with blinking eyes & flapping wings.
 */
export function CartoonOwl({ size = 56, running = false }) {
  return (
    <motion.svg
      width={size}
      height={size}
      viewBox="0 0 80 80"
      fill="none"
      animate={
        running
          ? { y: [0, -6, 0], rotate: [-3, 3, -3] }
          : { y: [0, -3, 0] }
      }
      transition={{ duration: running ? 0.65 : 2.2, repeat: Infinity, ease: "easeInOut" }}
      className="select-none shrink-0"
    >
      {/* Left Wing */}
      <motion.ellipse
        cx="18"
        cy="46"
        rx="9"
        ry="16"
        fill="#6366f1"
        animate={{ rotate: running ? [-18, 12, -18] : [-6, 6, -6] }}
        transition={{ duration: running ? 0.45 : 1.8, repeat: Infinity, ease: "easeInOut" }}
        style={{ originX: "22px", originY: "38px" }}
      />
      {/* Right Wing */}
      <motion.ellipse
        cx="62"
        cy="46"
        rx="9"
        ry="16"
        fill="#6366f1"
        animate={{ rotate: running ? [18, -12, 18] : [6, -6, 6] }}
        transition={{ duration: running ? 0.45 : 1.8, repeat: Infinity, ease: "easeInOut" }}
        style={{ originX: "58px", originY: "38px" }}
      />
      {/* Body */}
      <ellipse cx="40" cy="44" rx="22" ry="25" fill="#4f46e5" />
      <ellipse cx="40" cy="50" rx="14" ry="15" fill="#e0e7ff" />
      {/* Ear Tufts */}
      <polygon points="22,24 16,12 30,20" fill="#4338ca" />
      <polygon points="58,24 64,12 50,20" fill="#4338ca" />
      {/* Eyes */}
      <circle cx="31" cy="34" r="8" fill="#ffffff" />
      <circle cx="49" cy="34" r="8" fill="#ffffff" />
      <motion.g
        animate={{ scaleY: [1, 1, 0.1, 1] }}
        transition={{ duration: 3.4, repeat: Infinity, times: [0, 0.9, 0.95, 1] }}
        style={{ originY: "34px" }}
      >
        <circle cx="32" cy="34" r="4" fill="#0f172a" />
        <circle cx="50" cy="34" r="4" fill="#0f172a" />
        <circle cx="33.5" cy="32.5" r="1.4" fill="#ffffff" />
        <circle cx="51.5" cy="32.5" r="1.4" fill="#ffffff" />
      </motion.g>
      {/* Beak */}
      <polygon points="40,37 36,43 44,43" fill="#f59e0b" />
      {/* Feet */}
      <ellipse cx="32" cy="69" rx="5" ry="2.5" fill="#f59e0b" />
      <ellipse cx="48" cy="69" rx="5" ry="2.5" fill="#f59e0b" />
    </motion.svg>
  );
}

/**
 * Calm breathing SVG cartoon Turtle for sensory breaks.
 */
export function CartoonTurtle({ size = 56 }) {
  return (
    <motion.svg
      width={size}
      height={size}
      viewBox="0 0 80 80"
      fill="none"
      animate={{ y: [0, -4, 0] }}
      transition={{ duration: 3.2, repeat: Infinity, ease: "easeInOut" }}
      className="select-none shrink-0"
    >
      {/* Shell */}
      <path d="M16 48 C16 26, 56 26, 56 48 Z" fill="#10b981" />
      <path d="M24 44 C26 32, 46 32, 48 44" stroke="#047857" strokeWidth="3" strokeLinecap="round" />
      {/* Head */}
      <circle cx="62" cy="43" r="10" fill="#34d399" />
      <circle cx="65" cy="40" r="2.2" fill="#0f172a" />
      <circle cx="65.8" cy="39.3" r="0.8" fill="#ffffff" />
      <path d="M62 46 Q65 49 68 46" stroke="#065f46" strokeWidth="2" strokeLinecap="round" />
      {/* Legs */}
      <rect x="20" y="48" width="8" height="11" rx="4" fill="#34d399" />
      <rect x="44" y="48" width="8" height="11" rx="4" fill="#34d399" />
    </motion.svg>
  );
}

/**
 * Playful SVG Cartoon Panda for Student Portal.
 */
export function CartoonPanda({ size = 56 }) {
  return (
    <motion.svg
      width={size}
      height={size}
      viewBox="0 0 80 80"
      fill="none"
      animate={{ y: [0, -4, 0], rotate: [-2, 2, -2] }}
      transition={{ duration: 2.6, repeat: Infinity, ease: "easeInOut" }}
      className="select-none shrink-0"
    >
      <circle cx="22" cy="22" r="9" fill="#1e293b" />
      <circle cx="58" cy="22" r="9" fill="#1e293b" />
      <circle cx="40" cy="44" r="24" fill="#ffffff" stroke="#1e293b" strokeWidth="2.5" />
      <ellipse cx="30" cy="41" rx="6" ry="7.5" transform="rotate(-15 30 41)" fill="#1e293b" />
      <ellipse cx="50" cy="41" rx="6" ry="7.5" transform="rotate(15 50 41)" fill="#1e293b" />
      <circle cx="31" cy="40" r="2.2" fill="#ffffff" />
      <circle cx="49" cy="40" r="2.2" fill="#ffffff" />
      <ellipse cx="40" cy="49" rx="4" ry="2.8" fill="#1e293b" />
      <path d="M35 54 Q40 59 45 54" stroke="#1e293b" strokeWidth="2.2" strokeLinecap="round" fill="none" />
      <circle cx="24" cy="50" r="3.5" fill="#fda4af" opacity="0.7" />
      <circle cx="56" cy="50" r="3.5" fill="#fda4af" opacity="0.7" />
    </motion.svg>
  );
}

/**
 * Playful SVG Cartoon Fox for Student Portal.
 */
export function CartoonFox({ size = 56 }) {
  return (
    <motion.svg
      width={size}
      height={size}
      viewBox="0 0 80 80"
      fill="none"
      animate={{ y: [0, -5, 0] }}
      transition={{ duration: 2.1, repeat: Infinity, ease: "easeInOut" }}
      className="select-none shrink-0"
    >
      <polygon points="16,32 22,12 36,24" fill="#ea580c" />
      <polygon points="64,32 58,12 44,24" fill="#ea580c" />
      <ellipse cx="40" cy="46" rx="24" ry="20" fill="#f97316" />
      <path d="M18 46 Q40 68 62 46 Q52 64 40 66 Q28 64 18 46 Z" fill="#fff7ed" />
      <circle cx="31" cy="42" r="3.2" fill="#0f172a" />
      <circle cx="49" cy="42" r="3.2" fill="#0f172a" />
      <circle cx="32" cy="40.8" r="1.1" fill="#ffffff" />
      <circle cx="50" cy="40.8" r="1.1" fill="#ffffff" />
      <circle cx="40" cy="52" r="3.5" fill="#0f172a" />
    </motion.svg>
  );
}

/**
 * Illustrated SVG Sticker Badges (replaces all emoji stickers).
 */
export function CartoonBadge({ kind = "star", size = 30 }) {
  return (
    <motion.div
      initial={{ scale: 0.4, rotate: -14, opacity: 0 }}
      animate={{ scale: 1, rotate: 0, opacity: 1 }}
      whileHover={{ scale: 1.18, rotate: 6 }}
      transition={{ type: "spring", stiffness: 360, damping: 16 }}
      className="inline-flex items-center justify-center shrink-0"
      title={kind}
    >
      {kind === "owl" ? (
        <CartoonOwl size={size} />
      ) : kind === "trophy" ? (
        <svg width={size} height={size} viewBox="0 0 40 40" fill="none">
          <circle cx="20" cy="20" r="18" fill="#fef3c7" stroke="#f59e0b" strokeWidth="2" />
          <path d="M13 12 H27 V19 C27 23 24 26 20 26 C16 26 13 23 13 19 Z" fill="#f59e0b" />
          <rect x="18" y="26" width="4" height="5" fill="#d97706" />
          <rect x="14" y="30" width="12" height="3" rx="1.5" fill="#b45309" />
        </svg>
      ) : kind === "rocket" ? (
        <svg width={size} height={size} viewBox="0 0 40 40" fill="none">
          <circle cx="20" cy="20" r="18" fill="#e0e7ff" stroke="#6366f1" strokeWidth="2" />
          <path d="M20 8 C25 13 26 20 24 27 H16 C14 20 15 13 20 8 Z" fill="#4f46e5" />
          <circle cx="20" cy="18" r="3" fill="#ffffff" />
          <polygon points="16,27 20,33 24,27" fill="#f97316" />
        </svg>
      ) : (
        <svg width={size} height={size} viewBox="0 0 40 40" fill="none">
          <circle cx="20" cy="20" r="18" fill="#fef9c3" stroke="#eab308" strokeWidth="2" />
          <polygon
            points="20,8 23.5,15.5 31.5,16.5 25.5,22 27,30 20,26 13,30 14.5,22 8.5,16.5 16.5,15.5"
            fill="#facc15"
            stroke="#ca8a04"
            strokeWidth="1.2"
          />
        </svg>
      )}
    </motion.div>
  );
}

/**
 * Jitter-inspired kinetic cartoon track for Student interactive stories & lessons.
 */
export function JitterMotionTrack({ step = 0, total = 3, label = "Leo the Owl" }) {
  const pct = total > 1 ? Math.min(82, Math.round((step / (total - 1)) * 78)) : 45;
  return (
    <div className="relative bg-gradient-to-r from-indigo-50 via-sky-50 to-emerald-50 border border-indigo-200/80 rounded-2xl p-3.5 overflow-hidden">
      <div className="flex items-center justify-between text-[11px] font-bold text-indigo-800 mb-2">
        <span>{label} — Kinetic Story Track</span>
        <span className="px-2.5 py-0.5 rounded-full bg-white border border-indigo-200 text-indigo-700">
          Step {step + 1} / {total}
        </span>
      </div>
      <div className="relative h-14 bg-white/90 rounded-xl border border-indigo-100 flex items-center px-3 overflow-hidden">
        <div className="absolute inset-x-4 bottom-2.5 h-1.5 bg-indigo-100 rounded-full" />
        <motion.div
          animate={{ left: `${pct}%` }}
          transition={{ type: "spring", stiffness: 120, damping: 14 }}
          className="relative flex items-center"
        >
          <CartoonOwl size={44} running />
        </motion.div>
        <div className="ml-auto">
          <CartoonBadge kind="star" size={32} />
        </div>
      </div>
    </div>
  );
}
