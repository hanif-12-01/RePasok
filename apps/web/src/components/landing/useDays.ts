"use client";

import { useCallback, useEffect, useRef, useState } from "react";

const STEP = 800; // ms per hari

/** Hari H1 sampai H7 yang bisa diputar. Berhenti sendiri di H7, saat tab tersembunyi, atau di luar layar. */
export function useDays() {
  const [day, setDay] = useState(1);
  const [playing, setPlaying] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      setDay(Math.min(7, day + 1));
      if (day + 1 >= 7) setPlaying(false);
    }, STEP);
    return () => clearTimeout(timer);
  }, [playing, day]);

  useEffect(() => {
    if (!playing) return;
    const stop = () => setPlaying(false);
    const hidden = () => document.hidden && stop();
    const watch = new IntersectionObserver(([entry]) => !entry.isIntersecting && stop());
    if (ref.current) watch.observe(ref.current);
    document.addEventListener("visibilitychange", hidden);
    return () => {
      watch.disconnect();
      document.removeEventListener("visibilitychange", hidden);
    };
  }, [playing]);

  const pick = useCallback((next: number) => {
    setPlaying(false);
    setDay(next);
  }, []);
  const toggle = useCallback(() => {
    if (!playing && day === 7) setDay(1);
    setPlaying(!playing);
  }, [playing, day]);

  return { ref, day, playing, pick, toggle };
}
