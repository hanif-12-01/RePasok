import { DAYS, SHOPS, type Schedule, type ShopKey } from "@/lib/landing";
import styles from "./chart.module.css";

// Stok akhir harian: jadwal awal dan usulan. SVG tanpa dependensi; hari dan jadwal dikendalikan induknya.
const W = 560;
const H = 236;
const LEFT = 34;
const RIGHT = 14;
const TOP = 18;
const BOTTOM = 30;
const Y_MAX = 50; // sama untuk semua toko agar bisa dibandingkan

const x = (day: number) => LEFT + ((day - 1) * (W - LEFT - RIGHT)) / 6;
const y = (units: number) => TOP + (1 - units / Y_MAX) * (H - TOP - BOTTOM);
const line = (values: readonly number[]) =>
  values.map((v, i) => `${i ? "L" : "M"}${x(i + 1).toFixed(1)} ${y(v).toFixed(1)}`).join(" ");

type Props = { shop: ShopKey; schedule: Schedule; day: number; onDay: (day: number) => void };

export function StockChart({ shop, schedule, day, onDay }: Props) {
  const { capacity, closing } = SHOPS[shop];
  const series: Schedule[] = schedule === "awal" ? ["usulan", "awal"] : ["awal", "usulan"]; // yang aktif di atas

  return (
    <figure className={styles.chart} data-shop={shop}>
      <figcaption>
        <strong>Stok Toko {shop}, akhir hari</strong>
        <span className={styles.readout}>
          H{day}: awal <b>{closing.awal[day - 1]}</b> · usulan <b>{closing.usulan[day - 1]}</b> unit
        </span>
      </figcaption>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Stok akhir hari Toko ${shop} selama tujuh hari pada jadwal awal dan usulan, kapasitas rak ${capacity} unit. Angka lengkap ada pada tabel di bawah grafik.`}
      >
        {[0, 10, 20, 30, 40, 50].map((tick) => (
          <g key={tick}>
            <line x1={LEFT} x2={W - RIGHT} y1={y(tick)} y2={y(tick)} className={styles.grid} />
            <text x={LEFT - 8} y={y(tick) + 4} textAnchor="end">
              {tick}
            </text>
          </g>
        ))}
        {DAYS.map((d) => (
          <text key={d} x={x(d)} y={H - 8} textAnchor="middle" data-active={d === day}>
            H{d}
          </text>
        ))}
        <line x1={LEFT} x2={W - RIGHT} y1={y(capacity)} y2={y(capacity)} className={styles.capacity} />
        <text x={W - RIGHT} y={y(capacity) - 7} textAnchor="end">
          Kapasitas rak {capacity}
        </text>

        <line x1={0} x2={0} y1={TOP} y2={H - BOTTOM} className={styles.cursor} style={{ transform: `translateX(${x(day)}px)` }} />
        {series.map((name) => (
          <g key={name} className={styles.series} data-series={name} data-active={name === schedule}>
            <path d={line(closing[name])} />
            <circle cx={x(day)} cy={y(closing[name][day - 1])} r={name === schedule ? 6 : 4} />
          </g>
        ))}
        {DAYS.map((d) => (
          <rect key={d} x={x(d) - 40} y={TOP} width={80} height={H - TOP - BOTTOM} fill="transparent" onClick={() => onDay(d)}>
            <title>{`Akhir H${d}: awal ${closing.awal[d - 1]} unit, usulan ${closing.usulan[d - 1]} unit`}</title>
          </rect>
        ))}
      </svg>

      <details>
        <summary>Angka Toko {shop} per hari</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Akhir hari</th>
              <th scope="col">Jadwal awal</th>
              <th scope="col">Usulan</th>
            </tr>
          </thead>
          <tbody>
            {DAYS.map((d) => (
              <tr key={d}>
                <th scope="row">H{d}</th>
                <td>{closing.awal[d - 1]}</td>
                <td>{closing.usulan[d - 1]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
