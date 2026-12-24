"use client";

import { useState } from "react";
import styles from "@/app/landing.module.css";

// Stok akhir harian: jadwal awal vs usulan. Digambar sebagai SVG tanpa dependensi.
const W = 560;
const H = 250;
const LEFT = 36;
const RIGHT = 12;
const TOP = 16;
const BOTTOM = 30;
const Y_MAX = 50; // sama untuk semua toko agar bisa dibandingkan
const DAYS = [1, 2, 3, 4, 5, 6, 7];

const x = (day: number) => LEFT + ((day - 1) * (W - LEFT - RIGHT)) / 6;
const y = (units: number) => TOP + (1 - units / Y_MAX) * (H - TOP - BOTTOM);
const path = (values: number[]) =>
  values.map((v, i) => `${i ? "L" : "M"}${x(i + 1).toFixed(1)} ${y(v).toFixed(1)}`).join(" ");

export function StockChart({
  store,
  capacity,
  before,
  after,
}: {
  store: string;
  capacity: number;
  before: number[];
  after: number[];
}) {
  const [day, setDay] = useState<number | null>(null);
  const shown = day ?? 7;

  return (
    <figure className={styles.chart}>
      <figcaption>
        <strong>Stok Toko {store}</strong>
        <span className={styles.legend}>
          <i className={styles.keyBefore} aria-hidden="true" /> Jadwal awal
          <i className={styles.keyAfter} aria-hidden="true" /> Jadwal usulan
        </span>
      </figcaption>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Stok akhir harian Toko ${store} selama tujuh hari. Kapasitas ${capacity} unit. Angka lengkap ada pada tabel di bawah grafik.`}
        onMouseLeave={() => setDay(null)}
      >
        {[0, 10, 20, 30, 40, 50].map((tick) => (
          <g key={tick}>
            <line x1={LEFT} x2={W - RIGHT} y1={y(tick)} y2={y(tick)} className={styles.grid} />
            <text x={LEFT - 8} y={y(tick) + 4} textAnchor="end" className={styles.axis}>
              {tick}
            </text>
          </g>
        ))}
        {DAYS.map((d) => (
          <text key={d} x={x(d)} y={H - 8} textAnchor="middle" className={styles.axis}>
            H{d}
          </text>
        ))}

        <line x1={LEFT} x2={W - RIGHT} y1={y(capacity)} y2={y(capacity)} className={styles.capacity} />
        <text x={W - RIGHT} y={y(capacity) - 6} textAnchor="end" className={styles.axis}>
          Kapasitas rak {capacity}
        </text>

        {day ? <line x1={x(day)} x2={x(day)} y1={TOP} y2={H - BOTTOM} className={styles.cursor} /> : null}

        <path d={path(before)} className={styles.lineBefore} />
        <path d={path(after)} className={styles.lineAfter} />
        {DAYS.map((d) => (
          <g key={d}>
            <circle cx={x(d)} cy={y(before[d - 1])} r={4} className={styles.dotBefore} />
            <circle cx={x(d)} cy={y(after[d - 1])} r={4} className={styles.dotAfter} />
            {/* Area sentuh selebar satu hari */}
            <rect
              x={x(d) - 40}
              y={TOP}
              width={80}
              height={H - TOP - BOTTOM}
              fill="transparent"
              onMouseEnter={() => setDay(d)}
              onClick={() => setDay(d)}
            />
          </g>
        ))}
      </svg>

      <p className={styles.readout} aria-live="polite">
        Akhir hari ke-{shown}: awal <b>{before[shown - 1]}</b> unit, usulan <b>{after[shown - 1]}</b> unit
      </p>

      <details className={styles.tableToggle}>
        <summary>Lihat angka per hari</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Hari</th>
              <th scope="col">Jadwal awal</th>
              <th scope="col">Jadwal usulan</th>
            </tr>
          </thead>
          <tbody>
            {DAYS.map((d) => (
              <tr key={d}>
                <th scope="row">H{d}</th>
                <td>{before[d - 1]}</td>
                <td>{after[d - 1]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
