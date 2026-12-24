"use client";

// Mengatur panggung mana yang boleh memakai WebGL. Halaman punya beberapa panggung (hero, tantangan,
// tur, demo), tetapi hanya satu kanvas yang terpasang: panggung yang paling terlihat. Sisanya memakai
// gambar diam dengan susunan yang sama.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";

import type { SceneStatus, Variant } from "./network";

const NARROW = "(max-width: 900px)"; // sama dengan <source media> poster
const REDUCED = "(prefers-reduced-motion: reduce)";
const PHONE = "(max-width: 900px) and (pointer: coarse)";

/** null saat render server dan hidrasi, lalu true/false. */
export function useMedia(query: string): boolean | null {
  const subscribe = useCallback(
    (change: () => void) => {
      const media = window.matchMedia(query);
      media.addEventListener("change", change);
      return () => media.removeEventListener("change", change);
    },
    [query],
  );
  return useSyncExternalStore<boolean | null>(subscribe, () => window.matchMedia(query).matches, () => null);
}

export const useReducedMotion = () => useMedia(REDUCED);

/** Perangkat yang diberi poster dulu; 3D tetap bisa dinyalakan sendiri. */
function lightByDefault(): boolean {
  const device = navigator as Navigator & {
    deviceMemory?: number;
    connection?: { saveData?: boolean; effectiveType?: string };
  };
  return (
    window.matchMedia(PHONE).matches ||
    Boolean(device.connection?.saveData) ||
    /(^|-)2g$/.test(device.connection?.effectiveType ?? "") ||
    (device.deviceMemory ?? 8) <= 2
  );
}

type Shared = {
  active: string | null;
  /** Pilihan pengguna, berlaku untuk semua panggung. null: ikuti perangkat. */
  choice: boolean | null;
  failed: boolean;
};

const INITIAL: Shared = { active: null, choice: null, failed: false };
let shared = INITIAL;
const listeners = new Set<() => void>();
const ratios = new Map<string, number>();

function update(patch: Partial<Shared>) {
  shared = { ...shared, ...patch };
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Pindah hanya bila panggung lain jelas lebih terlihat, supaya tidak bolak-balik saat digulir. */
function choose() {
  const [best, ratio] = [...ratios].reduce((a, b) => (b[1] > a[1] ? b : a), ["", 0] as [string, number]);
  const now = shared.active === null ? -1 : (ratios.get(shared.active) ?? -1);
  if (best && best !== shared.active && ratio >= 0.3 && ratio > now + 0.15) update({ active: best });
}

const never = () => () => {};

export function useStage(id: string) {
  const ref = useRef<HTMLDivElement>(null);
  const memory = useRef({ turn: 0, zoom: 1 });
  const narrow = useMedia(NARROW);
  const reduced = useReducedMotion();
  const light = useSyncExternalStore(never, lightByDefault, () => true);
  const { active, choice, failed } = useSyncExternalStore(subscribe, () => shared, () => INITIAL);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const watch = new IntersectionObserver(
      ([entry]) => {
        ratios.set(id, entry.intersectionRatio);
        choose();
      },
      { threshold: [0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1] },
    );
    watch.observe(ref.current!);
    return () => {
      watch.disconnect();
      ratios.delete(id);
      if (shared.active === id) update({ active: null });
    };
  }, [id]);

  const onStatus = useCallback((status: SceneStatus) => {
    setLoaded(status === "ready");
    if (status === "failed") update({ failed: true });
  }, []);

  const hydrated = narrow !== null;
  const wants3d = choice ?? !light;
  const show = hydrated && wants3d && !failed && active === id;
  return {
    ref,
    memory,
    hydrated,
    variant: (narrow ? "mobile" : "desktop") as Variant,
    reduced: Boolean(reduced),
    wants3d,
    failed,
    /** Kanvas dipasang. */
    show,
    /** Kanvas sudah menampilkan model. */
    ready: show && loaded,
    onStatus,
    switch3d: (on: boolean) => update({ choice: on, failed: false }),
  };
}

export type Stage = ReturnType<typeof useStage>;
