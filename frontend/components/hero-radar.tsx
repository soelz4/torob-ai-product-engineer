"use client";

import { useState } from "react";
import { Pause, Play } from "lucide-react";
import type { Language } from "@/lib/types";

// Positions are illustrative signals, timed to the clockwise sweep.
const signals = [
  { x: 69, y: 24, delay: 0.8 },
  { x: 79, y: 55, delay: 2.2 },
  { x: 56, y: 70, delay: 3.6 },
  { x: 31, y: 73, delay: 4.9 },
  { x: 17, y: 45, delay: 6.2 },
  { x: 48, y: 20, delay: 7.9 },
];

export default function HeroRadar({ language }: { language: Language }) {
  const [paused, setPaused] = useState(false);
  const label = paused
    ? language === "fa"
      ? "ادامه حرکت رادار"
      : "Resume radar animation"
    : language === "fa"
      ? "توقف حرکت رادار"
      : "Pause radar animation";

  return (
    <div className="hero-radar" data-paused={paused}>
      <div className="radar-screen" aria-hidden="true">
        <span className="radar-ring radar-ring-outer" />
        <span className="radar-ring radar-ring-middle" />
        <span className="radar-ring radar-ring-inner" />
        <span className="radar-sweep" />
        <span className="radar-center" />
        {signals.map(({ x, y, delay }) => (
          <span
            key={`${x}-${y}`}
            className="radar-signal"
            style={{ left: `${x}%`, top: `${y}%`, animationDelay: `${delay}s` }}
          />
        ))}
        <span className="radar-mascot radar-mascot-one">
          <span className="radar-mascot-leaves" />
          <span className="radar-mascot-face" />
        </span>
        <span className="radar-mascot radar-mascot-two">
          <span className="radar-mascot-leaves" />
          <span className="radar-mascot-face" />
        </span>
      </div>
      <button
        type="button"
        className="radar-motion-toggle"
        aria-label={label}
        title={label}
        onClick={() => setPaused((value) => !value)}
      >
        {paused ? <Play size={14} /> : <Pause size={14} />}
      </button>
    </div>
  );
}
