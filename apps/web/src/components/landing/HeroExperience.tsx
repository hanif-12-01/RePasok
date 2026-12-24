"use client";

import dynamic from "next/dynamic";
import { useCallback, useRef, useState, useSyncExternalStore } from "react";

import posters from "../../../public/landing/v3/posters.json";
import { Pin } from "./Pin";
import styles from "./hero.module.css";
import { NODE_IDS, NODES, SWAPPED, describe } from "./network";
import type { Mode, NodeId, SceneHandle, SceneStatus } from "./network";

const NetworkScene = dynamic(() => import("./NetworkScene"), { ssr: false });

const NARROW = "(max-width: 900px)"; // sama dengan <source media> poster
const REDUCED = "(prefers-reduced-motion: reduce)";
const PHONE = "(max-width: 900px) and (pointer: coarse)";

/** null saat render server dan hidrasi, lalu true/false. */
function useMedia(query: string): boolean | null {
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

const never = () => () => {};

export default function HeroExperience() {
  const narrow = useMedia(NARROW);
  const reduced = useMedia(REDUCED);
  const light = useSyncExternalStore(never, lightByDefault, () => true);

  const [selected, setSelected] = useState<NodeId>("A");
  const [focused, setFocused] = useState(false);
  const [mode, setMode] = useState<Mode>("awal");
  const [pauseChoice, setPauseChoice] = useState<boolean | null>(null);
  const [threeChoice, setThreeChoice] = useState<boolean | null>(null);
  const [status, setStatus] = useState<SceneStatus>("loading");
  const handle = useRef<SceneHandle | null>(null);

  const hydrated = narrow !== null;
  const variant = narrow ? "mobile" : "desktop";
  const paused = pauseChoice ?? Boolean(reduced);
  const wants3d = threeChoice ?? !light;
  const showScene = hydrated && wants3d && status !== "failed";
  const ready = showScene && status === "ready";
  const info = describe(selected, mode);
  const points = posters[variant];

  function select(id: NodeId) {
    setSelected(id);
    setFocused(true);
  }

  function reset() {
    setSelected("A");
    setFocused(false);
    setMode("awal");
    handle.current?.reset();
  }

  function switch3d(on: boolean) {
    setStatus("loading");
    setThreeChoice(on);
  }

  const note = !wants3d
    ? "Tampilan ringan: gambar diam. Titik dan mode tetap bisa dipakai."
    : status === "failed"
      ? "Tampilan ringan: 3D tidak tersedia di perangkat ini."
      : ready
        ? "Seret model untuk memutar, atau pilih titiknya."
        : "Memuat model 3D…";

  return (
    <div className={styles.visual}>
      <div className={styles.stage} data-stage>
        {/* lapisan ringan: tampil sebelum 3D siap, atau bila 3D tidak dipakai */}
        <div
          className={styles.light}
          data-hidden={ready}
          style={
            focused && !ready
              ? { transform: "scale(1.1)", transformOrigin: `${points[selected].x * 100}% ${points[selected].y * 100}%` }
              : undefined
          }
        >
          <picture className={styles.poster}>
            <source media={NARROW} srcSet="/landing/v3/poster-mobile.webp" width={1170} height={960} />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/landing/v3/poster-desktop.webp"
              width={1600}
              height={1200}
              alt="Ilustrasi gudang distributor yang memasok Toko A, Toko B, dan Toko C"
              fetchPriority="high"
            />
          </picture>
          {hydrated && !ready && mode === "usulan" && (
            <svg
              className={styles.routes}
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              data-paused={paused}
              aria-hidden="true"
            >
              {SWAPPED.map((id) => {
                const from = points.warehouse;
                const to = points[id];
                const peak = Math.min(from.y, to.y) * 100 - 14;
                return (
                  <path
                    key={id}
                    d={`M${from.x * 100} ${from.y * 100} Q${(from.x + to.x) * 50} ${peak} ${to.x * 100} ${to.y * 100}`}
                    vectorEffect="non-scaling-stroke"
                  />
                );
              })}
            </svg>
          )}
          {hydrated &&
            !ready &&
            NODE_IDS.map((id) => (
              <Pin
                key={id}
                id={id}
                mode={mode}
                selected={selected === id}
                onSelect={select}
                style={{ left: `${points[id].x * 100}%`, top: `${points[id].y * 100}%` }}
              />
            ))}
        </div>

        {showScene && (
          <div className={styles.live} data-ready={ready} data-focused={focused}>
            <NetworkScene
              variant={variant}
              mode={mode}
              paused={paused}
              selected={selected}
              focused={focused}
              onSelect={select}
              onStatus={setStatus}
              handleRef={handle}
            />
          </div>
        )}
        {mode === "usulan" && <span className={styles.pending}>Belum disetujui</span>}
      </div>

      <div className={styles.panel}>
        {/* dirender juga di server supaya ruangnya sudah ada; baru terlihat setelah bisa dipakai */}
        <div className={styles.controls} data-pending={!hydrated}>
          <div className={styles.segment} role="group" aria-label="Jadwal yang ditampilkan">
            <button type="button" aria-pressed={mode === "awal"} onClick={() => setMode("awal")}>
              Kondisi awal
            </button>
            <button type="button" aria-pressed={mode === "usulan"} onClick={() => setMode("usulan")}>
              Usulan RePasok
            </button>
          </div>

          <div className={styles.tools} role="group" aria-label="Atur tampilan">
            {ready && (
              <>
                <button type="button" aria-label="Putar ke kiri" onClick={() => handle.current?.rotate(-10)}>‹</button>
                <button type="button" aria-label="Putar ke kanan" onClick={() => handle.current?.rotate(10)}>›</button>
                <button type="button" aria-label="Perkecil" onClick={() => handle.current?.zoom(-0.12)}>−</button>
                <button type="button" aria-label="Perbesar" onClick={() => handle.current?.zoom(0.12)}>+</button>
              </>
            )}
            {(ready || mode === "usulan") && (
              <button type="button" onClick={() => setPauseChoice(!paused)}>
                {paused ? "Lanjutkan gerak" : "Jeda gerak"}
              </button>
            )}
            <button type="button" onClick={reset}>Reset tampilan</button>
            <button type="button" onClick={() => switch3d(!wants3d || status === "failed")}>
              {!wants3d ? "Aktifkan 3D" : status === "failed" ? "Coba 3D lagi" : "Tampilan ringan"}
            </button>
          </div>
        </div>

        <p className={styles.caption}>
          Contoh jaringan distribusi · Data sintetis
          {mode === "usulan" && (
            <span className={styles.legend}>Alur informasi jadwal, bukan pengiriman barang</span>
          )}
        </p>
        <p className={styles.state} role="status" data-pending={!hydrated}>
          {note}
        </p>
      </div>

      <div className={styles.info} aria-live="polite">
        <p className={styles.who}>
          <strong>{NODES[selected].label}</strong>
          <em data-tone={info.tone}>{info.badge}</em>
        </p>
        {info.lines.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </div>
    </div>
  );
}
