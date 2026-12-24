"use client";

import dynamic from "next/dynamic";
import { useRef, useState, useSyncExternalStore } from "react";

import posters from "../../../public/landing/v3/posters.json";
import styles from "./hero3d.module.css";
import { NODES, NODE_IDS, type NodeId, type SceneHandle, type SceneStatus, type Variant } from "./network";

const NetworkScene = dynamic(() => import("./NetworkScene"), { ssr: false });

const NARROW = "(max-width: 900px)";

function watchWidth(change: () => void) {
  const query = window.matchMedia(NARROW);
  query.addEventListener("change", change);
  return () => query.removeEventListener("change", change);
}

export default function HeroExperience() {
  const variant = useSyncExternalStore<Variant | null>(
    watchWidth,
    () => (window.matchMedia(NARROW).matches ? "mobile" : "desktop"),
    () => null,
  );
  const [selected, setSelected] = useState<NodeId>("A");
  const [focused, setFocused] = useState(false);
  const [status, setStatus] = useState<SceneStatus>("loading");
  const handle = useRef<SceneHandle | null>(null);
  const node = NODES[selected];
  const ready = status === "ready";

  function select(id: NodeId) {
    setSelected(id);
    setFocused(true);
  }

  return (
    <div className={styles.visual}>
      <div className={styles.stage} data-stage>
        <picture className={styles.poster} data-hidden={ready}>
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
        {variant && status !== "failed" && (
          <div className={styles.live} data-ready={ready} data-focused={focused}>
            <NetworkScene
              variant={variant}
              selected={selected}
              focused={focused}
              onSelect={select}
              onStatus={setStatus}
              handleRef={handle}
            />
          </div>
        )}
        {variant && status === "failed" &&
          NODE_IDS.map((id) => {
            const point = posters[variant][id];
            return (
              <button
                key={id}
                type="button"
                className={styles.pin}
                data-tone={NODES[id].status}
                aria-pressed={selected === id}
                style={{ left: `${point.x * 100}%`, top: `${point.y * 100}%` }}
                onClick={() => setSelected(id)}
              >
                {NODES[id].label}
              </button>
            );
          })}
      </div>

      <div className={styles.controls}>
        {ready ? (
          <div className={styles.tools} role="group" aria-label="Atur tampilan 3D">
            <button type="button" aria-label="Putar ke kiri" onClick={() => handle.current?.rotate(-10)}>‹</button>
            <button type="button" aria-label="Putar ke kanan" onClick={() => handle.current?.rotate(10)}>›</button>
            <button
              type="button"
              onClick={() => {
                setSelected("A");
                setFocused(false);
                handle.current?.reset();
              }}
            >
              Reset tampilan
            </button>
          </div>
        ) : (
          <p className={styles.state} role="status">
            {status === "failed" ? "Tampilan ringan: 3D tidak tersedia di perangkat ini." : "Memuat model 3D…"}
          </p>
        )}
        <p className={styles.caption}>Contoh jaringan distribusi · Data sintetis</p>
      </div>

      <div className={styles.info} aria-live="polite">
        <p className={styles.who}>
          <strong>{node.label}</strong>
          <em data-tone={node.status}>{node.badge}</em>
        </p>
        <p>{node.lines[0]}</p>
        <p className={styles.muted}>{node.lines[1]}</p>
      </div>
    </div>
  );
}
