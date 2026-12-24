"use client";

import { useCallback, useSyncExternalStore } from "react";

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

export const useReducedMotion = () => useMedia("(prefers-reduced-motion: reduce)");
