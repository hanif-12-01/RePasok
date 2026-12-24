"use client";

import { useMemo, useRef, useState } from "react";

import { NetworkStage } from "./NetworkStage";
import styles from "./hero.module.css";
import { HOME, NODES, SWAPPED, arrivals, describe } from "./network";
import type { Mode, NodeId, SceneHandle } from "./network";
import stageStyles from "./stage.module.css";
import { useStage } from "./useStage";

export default function HeroExperience() {
  const stage = useStage("hero");
  const { hydrated, ready, wants3d, failed } = stage;

  const [selected, setSelected] = useState<NodeId>("A");
  const [focused, setFocused] = useState(false);
  const [mode, setMode] = useState<Mode>("awal");
  const [pauseChoice, setPauseChoice] = useState<boolean | null>(null);
  const handle = useRef<SceneHandle | null>(null);

  const paused = pauseChoice ?? stage.reduced;
  const info = describe(selected, mode);
  const chips = useMemo(() => arrivals(mode), [mode]);
  const pose = useMemo(() => (focused ? { at: selected, blend: 0.6, zoom: 1.16 } : HOME), [focused, selected]);
  const marks = useMemo(() => [selected], [selected]);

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

  const note = !wants3d
    ? "Tampilan ringan: gambar diam. Titik dan mode tetap bisa dipakai."
    : failed
      ? "Tampilan ringan: 3D tidak tersedia di perangkat ini."
      : ready
        ? "Seret model untuk memutar, atau pilih titiknya."
        : "Memuat model 3D…";

  return (
    <div className={styles.visual}>
      <div className={styles.stage}>
        <NetworkStage
          stage={stage}
          pose={pose}
          chips={chips}
          marks={marks}
          routes={mode === "usulan" ? SWAPPED : undefined}
          paused={paused}
          selected={selected}
          onSelect={select}
          handleRef={handle}
          alt="Ilustrasi gudang distributor yang memasok Toko A, Toko B, dan Toko C"
          priority
        >
          {mode === "usulan" && <span className={stageStyles.badge}>Belum disetujui</span>}
        </NetworkStage>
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
            <button type="button" onClick={() => stage.switch3d(!wants3d || failed)}>
              {!wants3d ? "Aktifkan 3D" : failed ? "Coba 3D lagi" : "Tampilan ringan"}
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
