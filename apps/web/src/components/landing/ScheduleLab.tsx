"use client";

import { useState } from "react";

import { DAYS, SCENARIOS, SHOPS, dayState, lateLabel, totals, type Schedule, type ShopKey } from "@/lib/landing";
import { StockChart } from "./StockChart";
import { WeekStrip } from "./WeekStrip";
import { CheckIcon, WarnIcon } from "./icons";
import styles from "./lab.module.css";
import { useDays } from "./useDays";

const { ab } = SCENARIOS.cases;
const before = totals(ab, "baseline");
const after = totals(ab, "proposed");
const LANES: ShopKey[] = ["A", "B"];

/** Satu kotak satu unit. Unit di atas kapasitas digambar di area penerimaan, tidak disembunyikan. */
function RackGrid({ shop, schedule, day }: { shop: ShopKey; schedule: Schedule; day: number }) {
  const state = dayState(shop, schedule, day);
  return (
    <div className={styles.rack} data-shop={shop}>
      <p className={styles.rackHead}>
        <strong>Toko {shop}</strong>
        <span data-units={state.units}>
          <b>{state.units}</b> dari {state.capacity} unit
        </span>
      </p>
      <div className={styles.cells} aria-hidden="true">
        {Array.from({ length: state.capacity }, (_, i) => (
          <i key={i} data-on={i < state.units} />
        ))}
      </div>
      <p className={styles.rackNote} data-risk={state.risk}>
        {state.risk && <WarnIcon />}
        <span>{state.note}.</span>
        {state.over > 0 && (
          <span className={styles.overflow} aria-hidden="true">
            {Array.from({ length: state.over }, (_, i) => (
              <i key={i} />
            ))}
          </span>
        )}
      </p>
    </div>
  );
}

/** Pembanding dua jadwal. Satu hari dan satu jadwal terpilih menggerakkan semua bagian sekaligus. */
export function ScheduleLab() {
  const [schedule, setSchedule] = useState<Schedule>("awal");
  const [tab, setTab] = useState<ShopKey>("A");
  const { ref, day, playing, pick, toggle } = useDays();
  const [open, setOpen] = useState(false); // rincian harian
  const proposal = schedule === "usulan";

  function reset() {
    pick(1);
    setSchedule("awal");
  }

  return (
    <div className={styles.lab} ref={ref} data-day={day} data-schedule={schedule}>
      <div className={styles.toolbar} data-js>
        <div className={styles.segment} role="group" aria-label="Jadwal yang dibandingkan">
          <button type="button" aria-pressed={!proposal} onClick={() => setSchedule("awal")}>
            Jadwal awal
          </button>
          <button type="button" aria-pressed={proposal} onClick={() => setSchedule("usulan")}>
            Usulan RePasok
          </button>
        </div>
        <p className={styles.synthetic}>Simulasi · Data sintetis</p>
      </div>

      <div className={styles.body}>
        <div className={styles.left}>
          <section aria-labelledby="lab-kalender">
            <h3 id="lab-kalender">Hari kiriman tiba</h3>
            <WeekStrip
              label={proposal ? "Hari tiba pada usulan" : "Hari tiba pada jadwal awal"}
              active={open ? day : undefined}
              rows={LANES.map((shop) => ({
                label: `Toko ${shop}`,
                day: SHOPS[shop].arrival[schedule],
                was: SHOPS[shop].arrival.awal,
                draft: proposal,
              }))}
            />
          </section>
        </div>

        <div className={styles.right}>
          <section aria-labelledby="lab-hasil" className={styles.summary}>
            <h3 id="lab-hasil">Hasil tujuh hari: awal → usulan</h3>
            <dl>
              <div>
                <dt>
                  Permintaan Toko A tak terpenuhi <small>unit, tepat waktu</small>
                </dt>
                <dd>
                  <s>{before.shortageA}</s> → {after.shortageA}
                </dd>
              </div>
              <div>
                <dt>
                  Kelebihan rak Toko B <small>unit, tepat waktu</small>
                </dt>
                <dd>
                  <s>{before.excessPartner}</s> → {after.excessPartner}
                </dd>
              </div>
              <div>
                <dt>
                  Skenario usulan yang aman <small>empat skenario</small>
                </dt>
                <dd>
                  {after.safeCount}/{ab.proposed.scenarios.length}
                </dd>
              </div>
            </dl>
          </section>
        </div>
      </div>

      <div className={styles.scenarios}>
        <h3 id="lab-skenario">Bagaimana bila kiriman terlambat?</h3>
        <p className={styles.hint}>
          Total tujuh hari untuk tiap kemungkinan, dalam unit.
        </p>
        <div className={styles.scroll} role="region" aria-labelledby="lab-skenario" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th scope="col">Skenario</th>
                <th scope="col">Kekurangan A, awal</th>
                <th scope="col">Kekurangan A, usulan</th>
                <th scope="col">Kelebihan B, awal</th>
                <th scope="col">Kelebihan B, usulan</th>
                <th scope="col">Kekurangan B, usulan</th>
                <th scope="col">Usulan</th>
              </tr>
            </thead>
            <tbody>
              {ab.proposed.scenarios.map((next, i) => {
                const first = ab.baseline.scenarios[i];
                return (
                  <tr key={i}>
                    <th scope="row">{lateLabel(next.lateA, next.latePartner, "B")}</th>
                    <td>{first.shortageA}</td>
                    <td>{next.shortageA}</td>
                    <td>{first.excessPartner}</td>
                    <td>{next.excessPartner}</td>
                    <td>{next.shortagePartner}</td>
                    <td className={styles.verdict} data-safe={next.safe}>
                      {next.safe ? <CheckIcon /> : <WarnIcon />}
                      {next.safe ? "Aman" : "Berisiko"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <details className={styles.daily} onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary>Lihat stok hari demi hari</summary>
        <div className={styles.dailyBar} data-js>
        <div className={styles.scrub}>
          <input
            type="range"
            min={1}
            max={7}
            value={day}
            aria-label="Hari"
            aria-valuetext={`Akhir hari ${day}`}
            onChange={(event) => pick(Number(event.target.value))}
          />
          <div role="group" aria-label="Pilih hari">
            {DAYS.map((d) => (
              <button key={d} type="button" aria-pressed={d === day} onClick={() => pick(d)}>
                H{d}
              </button>
            ))}
          </div>
        </div>
        <div className={styles.play}>
          <button type="button" onClick={toggle}>
            {playing ? "Jeda" : "Putar 7 hari"}
          </button>
          <button type="button" onClick={reset}>
            Reset
          </button>
        </div>
        </div>
        <p className={styles.status} role="status">
          Akhir H{day}, {proposal ? "usulan (belum disetujui)" : "jadwal awal"}
        </p>
        <div className={styles.body}>
          <div className={styles.left}>
            <section aria-labelledby="lab-grafik" className={styles.charts} data-tab={tab}>
              <div className={styles.chartHead}>
                <h3 id="lab-grafik">Stok selama tujuh hari</h3>
                <p className={styles.legend}>
                  <span data-series="awal">Jadwal awal</span>
                  <span data-series="usulan">Usulan</span>
                </p>
                <div className={`${styles.segment} ${styles.tabs}`} role="group" aria-label="Grafik toko" data-js>
                  {LANES.map((shop) => (
                    <button key={shop} type="button" aria-pressed={tab === shop} onClick={() => setTab(shop)}>
                      Toko {shop}
                    </button>
                  ))}
                </div>
              </div>
              {LANES.map((shop) => (
                <StockChart key={shop} shop={shop} schedule={schedule} day={day} onDay={pick} />
              ))}
            </section>
          </div>
          <div className={styles.right}>
            <section aria-labelledby="lab-rak">
              <h3 id="lab-rak">Isi rak, akhir H{day}</h3>
              {LANES.map((shop) => (
                <RackGrid key={shop} shop={shop} schedule={schedule} day={day} />
              ))}
              <p className={styles.hint}>Satu kotak adalah satu unit pada akhir hari, bukan stok tertinggi hari itu.</p>
            </section>
          </div>
        </div>
      </details>
    </div>
  );
}
