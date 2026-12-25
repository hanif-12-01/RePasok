"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { NetworkStage } from "./NetworkStage";
import styles from "./hero.module.css";
import { HOME, NODES, SWAPPED, arrivals, describe } from "./network";
import type { Mode, NodeId } from "./network";
import { useStage } from "./useStage";

export default function HeroExperience() {
  const stage = useStage("hero");
  const { hydrated, ready } = stage;

  const [selected, setSelected] = useState<NodeId>("A");
  const [focused, setFocused] = useState(false);
  const [mode, setMode] = useState<Mode>("awal");
  // Pembanding jadwal baru muncul setelah pengunjung memilih menjelajah, supaya layar pertama tetap ringkas.
  const [exploring, setExploring] = useState(false);
  const segment = useRef<HTMLDivElement>(null);

  // Tombol "Jelajahi" hilang saat ditekan; fokusnya diteruskan ke penggantinya.
  useEffect(() => {
    if (exploring && document.activeElement === document.body)
      segment.current?.querySelector("button")?.focus({ preventScroll: true });
  }, [exploring]);

  const info = describe(selected, mode);
  const chips = useMemo(() => arrivals(mode), [mode]);
  const pose = useMemo(() => (focused ? { at: selected, blend: 0.6, zoom: 1.16 } : HOME), [focused, selected]);
  const marks = useMemo(() => [selected], [selected]);

  function select(id: NodeId) {
    setSelected(id);
    setFocused(true);
    setExploring(true);
  }

  return (
    <div className={styles.visual}>
      <div className={styles.stage}>
        <NetworkStage
          stage={stage}
          pose={pose}
          chips={chips}
          marks={marks}
          routes={mode === "usulan" ? SWAPPED : undefined}
          paused
          selected={selected}
          onSelect={select}
          alt="Ilustrasi gudang distributor yang memasok Toko A, Toko B, dan Toko C"
          priority
        />
      </div>

      <div className={styles.panel}>
        {/* dirender juga di server supaya ruangnya sudah ada; baru terlihat setelah bisa dipakai */}
        <div className={styles.controls} data-pending={!hydrated}>
          {exploring ? (
            <div className={styles.segment} role="group" aria-label="Jadwal yang ditampilkan" ref={segment}>
              <button type="button" aria-pressed={mode === "awal"} onClick={() => setMode("awal")}>
                Kondisi awal
              </button>
              <button type="button" aria-pressed={mode === "usulan"} onClick={() => setMode("usulan")}>
                Usulan RePasok
              </button>
            </div>
          ) : (
            <button type="button" className={styles.explore} onClick={() => setExploring(true)}>
              Jelajahi gambar ini
            </button>
          )}
        </div>

        <p className={styles.caption}>
          Contoh jaringan distribusi · Data sintetis
          {mode === "usulan" && (
            <span className={styles.legend}>Alur informasi jadwal, bukan pengiriman barang</span>
          )}
        </p>
        <p className={styles.state} role="status" data-pending={!hydrated || !exploring}>
          {ready ? "Seret model untuk memutar, atau pilih titiknya." : "Pilih titik pada gambar untuk melihat kondisinya."}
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
