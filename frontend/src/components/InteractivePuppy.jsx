import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";

/**
 * Cursor-tracking animated puppy that peeks over the login card,
 * follows the mouse with its eyes & head, and covers its eyes on password focus.
 */
export default function InteractivePuppy({ hideEyes = false }) {
  const [look, setLook] = useState({ x: 0, y: 0 });

  useEffect(() => {
    const onMove = (e) => {
      const nx = (e.clientX / window.innerWidth - 0.5) * 2; // -1 to 1
      const ny = (e.clientY / window.innerHeight - 0.5) * 2;
      setLook({
        x: Math.max(-1, Math.min(1, nx)),
        y: Math.max(-1, Math.min(1, ny)),
      });
    };
    window.addEventListener("mousemove", onMove);
    return () => window.removeEventListener("mousemove", onMove);
  }, []);

  const pupilX = look.x * 4.5;
  const pupilY = look.y * 3.5;
  const headRotate = look.x * 5;

  return (
    <div className="relative flex justify-center -mb-6 z-20 pointer-events-none select-none">
      <motion.svg
        width="156"
        height="118"
        viewBox="0 0 160 120"
        fill="none"
        animate={{ rotate: hideEyes ? 0 : headRotate }}
        transition={{ type: "spring", stiffness: 180, damping: 16 }}
      >
        {/* Left Floppy Ear */}
        <motion.path
          d="M36 42 C18 36, 14 66, 28 74 C36 78, 44 64, 44 52 Z"
          fill="#f59e0b"
          stroke="#b45309"
          strokeWidth="2.5"
          animate={{ rotate: look.x * -6 }}
          style={{ originX: "40px", originY: "46px" }}
        />
        {/* Right Floppy Ear */}
        <motion.path
          d="M124 42 C142 36, 146 66, 132 74 C124 78, 116 64, 116 52 Z"
          fill="#f59e0b"
          stroke="#b45309"
          strokeWidth="2.5"
          animate={{ rotate: look.x * -6 }}
          style={{ originX: "120px", originY: "46px" }}
        />

        {/* Head */}
        <ellipse cx="80" cy="64" rx="44" ry="38" fill="#fbbf24" stroke="#b45309" strokeWidth="2.5" />
        {/* Cute White Face Patch */}
        <path
          d="M80 28 C72 28, 68 48, 60 60 C52 72, 60 94, 80 94 C100 94, 108 72, 100 60 C92 48, 88 28, 80 28 Z"
          fill="#fffbeb"
        />

        {/* Eyes */}
        <g>
          <ellipse cx="61" cy="58" rx="9.5" ry="10.5" fill="#ffffff" stroke="#78350f" strokeWidth="1.8" />
          <ellipse cx="99" cy="58" rx="9.5" ry="10.5" fill="#ffffff" stroke="#78350f" strokeWidth="1.8" />
          <motion.circle
            cx={61 + pupilX}
            cy={58 + pupilY}
            r="5"
            fill="#1e293b"
            transition={{ type: "spring", stiffness: 300, damping: 20 }}
          />
          <motion.circle
            cx={99 + pupilX}
            cy={58 + pupilY}
            r="5"
            fill="#1e293b"
            transition={{ type: "spring", stiffness: 300, damping: 20 }}
          />
          <circle cx={62.5 + pupilX} cy={56 + pupilY} r="1.8" fill="#ffffff" />
          <circle cx={100.5 + pupilX} cy={56 + pupilY} r="1.8" fill="#ffffff" />
        </g>

        {/* Nose & Happy Smile */}
        <ellipse cx="80" cy="70" rx="6" ry="4.2" fill="#1e293b" />
        <path d="M73 77 Q80 84 87 77" stroke="#78350f" strokeWidth="2.4" strokeLinecap="round" fill="none" />
        <path d="M76 80 Q80 88 84 80" fill="#fb7185" />

        {/* Paws Peeking on Card Edge (Raise to cover eyes when typing password) */}
        <motion.g
          animate={{ y: hideEyes ? -34 : 0, x: hideEyes ? 8 : 0 }}
          transition={{ type: "spring", stiffness: 260, damping: 18 }}
        >
          <ellipse cx="48" cy="102" rx="13" ry="10" fill="#fffbeb" stroke="#b45309" strokeWidth="2.2" />
          <line x1="44" y1="98" x2="44" y2="105" stroke="#d97706" strokeWidth="1.6" strokeLinecap="round" />
          <line x1="52" y1="98" x2="52" y2="105" stroke="#d97706" strokeWidth="1.6" strokeLinecap="round" />
        </motion.g>
        <motion.g
          animate={{ y: hideEyes ? -34 : 0, x: hideEyes ? -8 : 0 }}
          transition={{ type: "spring", stiffness: 260, damping: 18 }}
        >
          <ellipse cx="112" cy="102" rx="13" ry="10" fill="#fffbeb" stroke="#b45309" strokeWidth="2.2" />
          <line x1="108" y1="98" x2="108" y2="105" stroke="#d97706" strokeWidth="1.6" strokeLinecap="round" />
          <line x1="116" y1="98" x2="116" y2="105" stroke="#d97706" strokeWidth="1.6" strokeLinecap="round" />
        </motion.g>
      </motion.svg>
    </div>
  );
}
