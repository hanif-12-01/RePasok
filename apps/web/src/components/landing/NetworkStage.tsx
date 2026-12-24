"use client";

// Satu panggung gudang dan toko: poster dengan label HTML, lalu model 3D bila panggung ini sedang aktif.
import dynamic from "next/dynamic";
import type { ReactNode, RefObject } from "react";

import posters from "../../../public/landing/v3/posters.json";
import { Pin } from "./Pin";
import { HOME, NODE_IDS, VAN_ROUTE, VAN_START, project } from "./network";
import type { Chips, NodeId, Pose, SceneHandle, Stock, Trip, Variant } from "./network";
import styles from "./stage.module.css";
import type { Stage } from "./useStage";

const NetworkScene = dynamic(() => import("./NetworkScene"), { ssr: false });

const NONE: NodeId[] = [];
const SIZE = { desktop: [1600, 1200], mobile: [1170, 960] } as const;

type Props = {
  stage: Stage;
  chips: Chips;
  alt: string;
  pose?: Pose;
  pins?: NodeId[];
  marks?: NodeId[];
  routes?: NodeId[];
  stock?: Stock;
  trip?: Trip;
  onTripEnd?: () => void;
  paused?: boolean;
  selected?: NodeId;
  onSelect?: (id: NodeId) => void;
  handleRef?: RefObject<SceneHandle | null>;
  /** Panel gelap dengan tepi membulat; tanpa ini model berdiri bebas (hero). */
  framed?: boolean;
  priority?: boolean;
  children?: ReactNode;
};

/** Jalur kendaraan di atas poster, dalam satuan piksel poster. */
function vanPath(variant: Variant): string {
  const [w, h] = SIZE[variant];
  const at = ([x, z]: [number, number]) => {
    const point = project(variant, w / h, [x, 0.6, z]);
    return `${(point.x * w).toFixed(1)} ${(point.y * h).toFixed(1)}`;
  };
  return VAN_ROUTE.reduce(
    (path, { to, via }) => `${path} ${via ? `Q${at(via)} ` : "L"}${at(to)}`,
    `M${at(VAN_START)}`,
  );
}

export function NetworkStage({
  stage, chips, alt, pose = HOME, pins = NODE_IDS, marks = NONE, routes = NONE, stock, trip = "dock", onTripEnd,
  paused = false, selected, onSelect, handleRef, framed, priority, children,
}: Props) {
  const { variant, hydrated, ready, show } = stage;
  const points = posters[variant];
  const [w, h] = SIZE[variant];
  const focus = pose.at ? points[pose.at] : null;
  // titik poster yang berada di tengah bingkai, sama dengan yang dituju kamera 3D
  const cx = 0.5 + ((focus?.cx ?? 0.5) - 0.5) * pose.blend;
  const cy = 0.5 + ((focus?.cy ?? 0.5) - 0.5) * pose.blend;
  const place = (point: { x: number; y: number }) => {
    const x = 0.5 + (point.x - cx) * pose.zoom;
    const y = 0.5 + (point.y - cy) * pose.zoom;
    const inside = x > 0.02 && x < 0.98 && y > 0.04 && y < 1;
    return { left: `${x * 100}%`, top: `${y * 100}%`, visibility: inside ? undefined : ("hidden" as const) };
  };

  return (
    <div className={framed ? styles.frame : styles.free} ref={stage.ref} data-stage-3d={ready}>
      <div className={styles.film} data-stage>
        {/* lapisan ringan: tampil sebelum 3D siap, atau bila 3D tidak dipakai */}
        <div className={styles.light} data-hidden={ready}>
          <div
            className={styles.zoom}
            style={{
              transform: `translate(${(0.5 - cx) * pose.zoom * 100}%, ${(0.5 - cy) * pose.zoom * 100}%) scale(${pose.zoom})`,
            }}
          >
            <picture className={styles.poster}>
              <source media="(max-width: 900px)" srcSet="/landing/v3/poster-mobile.webp" width={1170} height={960} />
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src="/landing/v3/poster-desktop.webp"
                width={1600}
                height={1200}
                alt={alt}
                loading={priority ? undefined : "lazy"}
                fetchPriority={priority ? "high" : undefined}
              />
            </picture>
            {hydrated && !ready && (
              <svg className={styles.overlay} viewBox={`0 0 ${w} ${h}`} data-paused={paused} aria-hidden="true">
                {routes.map((id) => {
                  const from = points.warehouse;
                  const to = points[id];
                  const peak = Math.min(from.y, to.y) * h - 0.14 * h;
                  return (
                    <path
                      key={id}
                      className={styles.route}
                      d={`M${from.x * w} ${from.y * h} Q${((from.x + to.x) * w) / 2} ${peak} ${to.x * w} ${to.y * h}`}
                      vectorEffect="non-scaling-stroke"
                    />
                  );
                })}
                {trip !== "dock" && (
                  <>
                    <path className={styles.road} d={vanPath(variant)} vectorEffect="non-scaling-stroke" pathLength={1} />
                    <circle
                      className={styles.van}
                      r={w * 0.013}
                      style={{ offsetPath: `path("${vanPath(variant)}")` }}
                      onAnimationEnd={onTripEnd}
                    />
                  </>
                )}
              </svg>
            )}
          </div>
          {hydrated &&
            !ready &&
            pins.map((id) => (
              <Pin
                key={id}
                id={id}
                chip={chips[id]}
                selected={selected === id}
                onSelect={onSelect}
                style={place(points[id])}
              />
            ))}
        </div>

        {show && (
          <div className={styles.live} data-ready={ready} data-focused={Boolean(pose.at)}>
            <NetworkScene
              variant={variant}
              pose={pose}
              chips={chips}
              pins={pins}
              marks={marks}
              routes={routes}
              stock={stock}
              trip={trip}
              onTripEnd={onTripEnd}
              paused={paused}
              selected={selected}
              onSelect={onSelect}
              onStatus={stage.onStatus}
              handleRef={handleRef}
              memory={stage.memory}
            />
          </div>
        )}
      </div>
      {children}
      {framed && hydrated && (
        <button
          type="button"
          className={styles.switch}
          onClick={() => stage.switch3d(!stage.wants3d || stage.failed)}
        >
          {!stage.wants3d ? "Aktifkan 3D" : stage.failed ? "Coba 3D lagi" : "Tampilan ringan"}
        </button>
      )}
    </div>
  );
}
