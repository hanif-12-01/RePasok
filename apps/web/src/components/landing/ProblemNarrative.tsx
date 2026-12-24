"use client";

import { useMemo, useState } from "react";

import { DAYS, SCENARIOS, SHOPS, dayState, totals, type ShopKey } from "@/lib/landing";
import { NetworkStage } from "./NetworkStage";
import { WarnIcon } from "./icons";
import { arrivals, type NodeId } from "./network";
import styles from "./problem.module.css";
import { useDays } from "./useDays";
import { useStage } from "./useStage";

const before = totals(SCENARIOS.cases.ab, "baseline");
const CHIPS = arrivals("awal");

/** Satu adegan, dua toko: pilih toko dan hari, adegan serta angkanya ikut berubah. */
export function ProblemNarrative() {
  const [shop, setShop] = useState<ShopKey>("A");
  const { ref, day, playing, pick, toggle } = useDays();
  const stage = useStage("tantangan");

  const data = SHOPS[shop];
  const now = dayState(shop, "awal", day);
  const pose = useMemo(() => ({ at: shop, blend: 1, zoom: 2.15 }), [shop]);
  const marks = useMemo<NodeId[]>(() => [shop], [shop]);
  const stock = useMemo(
    () => ({
      A: { units: SHOPS.A.closing.awal[day - 1], capacity: SHOPS.A.capacity },
      B: { units: SHOPS.B.closing.awal[day - 1], capacity: SHOPS.B.capacity },
    }),
    [day],
  );

  return (
    <div className={styles.grid} ref={ref}>
      <div className={styles.scene}>
        <NetworkStage
          stage={stage}
          pose={pose}
          chips={CHIPS}
          pins={marks}
          marks={marks}
          stock={stock}
          paused={stage.reduced}
          framed
          alt={`Ilustrasi Toko ${shop} dari dekat`}
        >
          <p className={styles.tag} data-risk={now.risk}>
            <span>
              Toko {shop} · akhir H{day}
            </span>
            <strong>
              {now.units} dari {now.capacity} unit
            </strong>
          </p>
        </NetworkStage>
        <p className={styles.caption}>
          Ilustrasi · Data sintetis. Tumpukan kardus kira-kira sebanding dengan stok; angkanya yang menjadi acuan.
        </p>
      </div>

      <div className={styles.panel}>
        <div className={styles.segment} role="group" aria-label="Toko yang ditampilkan" data-js>
          {(["A", "B"] as const).map((id) => (
            <button key={id} type="button" aria-pressed={shop === id} onClick={() => setShop(id)}>
              Toko {id}
            </button>
          ))}
        </div>

        <div className={styles.big}>
          <p>
            <strong>{data.stock}</strong>
            <span>
              {shop === "A" ? "unit di rak" : `dari ${data.capacity} unit di rak`}
              <small>sebelum H1</small>
            </span>
          </p>
          <ul>
            <li>Terjual {data.demand} unit per hari</li>
            <li>Kiriman {SCENARIOS.qty} unit tiba H{data.arrival.awal}</li>
            <li>Kapasitas rak {data.capacity} unit</li>
          </ul>
        </div>

        <p className={styles.risk}>
          <WarnIcon />
          <span>
            {shop === "A" ? (
              <>
                <b>{before.shortageA} unit permintaan tak terpenuhi</b> dalam tujuh hari, walau kiriman tepat waktu.
              </>
            ) : (
              <>
                <b>{before.excessPartner} unit melebihi kapasitas rak</b> saat kiriman tiba, walau tepat waktu.
              </>
            )}
          </span>
        </p>

        <div className={styles.week}>
          <div className={styles.weekHead}>
            <h3>Stok Toko {shop} tiap akhir hari</h3>
            <button type="button" onClick={toggle} data-js>
              {playing ? "Jeda" : "Putar 7 hari"}
            </button>
          </div>
          <div className={styles.days} role="group" aria-label={`Stok akhir hari Toko ${shop}`}>
            {DAYS.map((d) => {
              const state = dayState(shop, "awal", d);
              return (
                <button
                  key={d}
                  type="button"
                  aria-pressed={d === day}
                  aria-label={`H${d}: ${state.units} unit${state.over ? `, ${state.over} di luar rak` : ""}${state.empty ? ", rak kosong" : ""}${d === data.arrival.awal ? ", kiriman tiba" : ""}`}
                  data-risk={state.risk}
                  onClick={() => pick(d)}
                >
                  <span className={styles.bar} aria-hidden="true">
                    <i style={{ height: `${(Math.min(state.units, 50) / 50) * 100}%` }} />
                    <em style={{ bottom: `${(data.capacity / 50) * 100}%` }} />
                  </span>
                  <b>{state.units}</b>
                  <span>H{d}</span>
                  {d === data.arrival.awal && <small>tiba</small>}
                </button>
              );
            })}
          </div>
          <p className={styles.note} role="status" data-risk={now.risk}>
            Akhir H{day}: {now.units} unit. {now.note}.
          </p>
        </div>
      </div>
    </div>
  );
}
