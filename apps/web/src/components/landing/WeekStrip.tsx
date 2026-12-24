import { DAYS } from "@/lib/landing";
import styles from "./week.module.css";

export type WeekRow = {
  label: string;
  day: number;
  /** Jadwal awal, bila `day` berbeda darinya. */
  was?: number;
  /** Usulan yang belum disahkan: garis luar, bukan terisi. */
  draft?: boolean;
};

/** Kalender tujuh hari. Penanda hari tiba bergeser saat jadwalnya berubah. */
export function WeekStrip({ label, rows, active }: { label: string; rows: WeekRow[]; active?: number }) {
  return (
    <div className={styles.week}>
      <div className={styles.row} aria-hidden="true">
        <span />
        <div className={styles.track}>
          {DAYS.map((d) => (
            <span key={d} className={styles.head} data-active={d === active}>
              H{d}
            </span>
          ))}
        </div>
      </div>
      <ul aria-label={label}>
        {rows.map((row) => (
          <li key={row.label} className={styles.row}>
            <span className={styles.label}>{row.label}</span>
            <div className={styles.track}>
              {DAYS.map((d) => (
                <i key={d} data-active={d === active} style={{ gridColumn: d }} aria-hidden="true" />
              ))}
              {row.was !== undefined && row.was !== row.day && (
                <span className={styles.origin} style={{ gridColumn: row.was }} aria-hidden="true">
                  semula
                </span>
              )}
              <span
                className={styles.chip}
                data-draft={Boolean(row.draft)}
                style={{ transform: `translateX(${(row.day - 1) * 100}%)` }}
              >
                <b>
                  {row.draft ? "Usul" : "Tiba"} H{row.day}
                </b>
              </span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
