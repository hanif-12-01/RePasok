import styles from "@/app/landing.module.css";

const DAYS = [1, 2, 3, 4, 5, 6, 7];

export interface StripRow {
  label: string;
  arrival: number;
  /** Tanggal usulan yang belum disahkan. */
  proposed?: number;
}

/** Kalender tujuh hari: kapan kiriman tiap toko tiba. */
export function WeekStrip({ label, rows }: { label: string; rows: StripRow[] }) {
  return (
    <div className={styles.week} role="table" aria-label={label}>
      <div role="row" className={styles.weekRow}>
        <span role="columnheader" className={styles.srOnly}>
          Toko
        </span>
        <span aria-hidden="true" />
        {DAYS.map((d) => (
          <span key={d} role="columnheader" className={styles.weekHead}>
            H{d}
          </span>
        ))}
      </div>
      {rows.map((row) => (
        <div key={row.label} role="row" className={styles.weekRow}>
          <span role="rowheader">{row.label}</span>
          {DAYS.map((d) => {
            const isArrival = d === row.arrival;
            const isProposed = d === row.proposed && !isArrival;
            return (
              <span
                key={d}
                role="cell"
                className={isArrival ? styles.dayArrive : isProposed ? styles.dayProposed : styles.day}
              >
                {isArrival ? "Tiba" : isProposed ? "Usul" : ""}
              </span>
            );
          })}
        </div>
      ))}
    </div>
  );
}
