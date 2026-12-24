"use client";

import { useMemo } from "react";

import { DAYS, SCENARIOS, SHOPS, dayState, totals, type ShopKey } from "@/lib/landing";
import { NetworkStage } from "./NetworkStage";
import { Photo } from "./Photo";
import { WarnIcon } from "./icons";
import { arrivals, type NodeId, type Pose } from "./network";
import styles from "./problem.module.css";
import { useDays } from "./useDays";
import { useStage } from "./useStage";

const before = totals(SCENARIOS.cases.ab, "baseline");
const EMPTY_DAY = SHOPS.A.closing.awal.indexOf(0) + 1;
const CHIPS = arrivals("awal");
const PAIR: NodeId[] = ["A", "B"];
const POSE: Pose = { at: "A", blend: 0.55, zoom: 1.3 };

function Shop({ shop, day, onDay }: { shop: ShopKey; day: number; onDay: (day: number) => void }) {
  const data = SHOPS[shop];
  const now = dayState(shop, "awal", day);
  return (
    <article className={styles.shop} aria-labelledby={`tantangan-${shop}`}>
      <div className={styles.photo}>
        <Photo
          name={shop === "A" ? "rak-kosong" : "kardus-menumpuk"}
          sizes="(max-width: 900px) 100vw, 260px"
        />
        <p className={styles.tag} data-risk={now.risk}>
          <span>Akhir H{day}</span>
          <strong>
            {now.units} dari {now.capacity} unit
          </strong>
        </p>
      </div>

      <div className={styles.body}>
        <h3 id={`tantangan-${shop}`}>
          Toko {shop} {shop === "A" ? "kehabisan barang" : "kelebihan barang"}
        </h3>
        <dl className={styles.facts}>
          <div>
            <dt>Stok awal</dt>
            <dd>{data.stock} unit</dd>
          </div>
          <div>
            <dt>Terjual</dt>
            <dd>{data.demand} per hari</dd>
          </div>
          <div>
            <dt>Kiriman tiba</dt>
            <dd>H{data.arrival.awal}</dd>
          </div>
        </dl>

        <div className={styles.days} role="group" aria-label={`Stok akhir hari Toko ${shop}`}>
          {DAYS.map((d) => {
            const state = dayState(shop, "awal", d);
            const due = d === data.arrival.awal;
            return (
              <button
                key={d}
                type="button"
                aria-pressed={d === day}
                aria-label={`H${d}: ${state.units} unit${state.over ? `, ${state.over} di luar rak` : ""}${state.empty ? ", rak kosong" : ""}${due ? ", kiriman tiba" : ""}`}
                data-risk={state.risk}
                onClick={() => onDay(d)}
              >
                <span className={styles.bar} aria-hidden="true">
                  <i style={{ height: `${(Math.min(state.units, 50) / 50) * 100}%` }} />
                  <em style={{ bottom: `${(data.capacity / 50) * 100}%` }} />
                </span>
                <b>{state.units}</b>
                <span>H{d}</span>
                {due && <small>tiba</small>}
              </button>
            );
          })}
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
      </div>
    </article>
  );
}

/** Dua toko berdampingan. Satu hari terpilih menggerakkan keduanya. */
export function ProblemNarrative() {
  const { ref, day, playing, pick, toggle } = useDays();
  const a = dayState("A", "awal", day);
  const b = dayState("B", "awal", day);
  const stage = useStage("tantangan");
  const stock = useMemo(
    () => ({
      A: { units: SHOPS.A.closing.awal[day - 1], capacity: SHOPS.A.capacity },
      B: { units: SHOPS.B.closing.awal[day - 1], capacity: SHOPS.B.capacity },
    }),
    [day],
  );

  return (
    <div ref={ref}>
      <div className={styles.toolbar}>
        <p role="status">
          <b>Akhir H{day}</b> Toko A: {a.units} unit. Toko B: {b.units} unit
          {b.over > 0 && `, ${b.over} di luar rak`}.
        </p>
        <button type="button" onClick={toggle} data-js>
          {playing ? "Jeda" : "Putar 7 hari"}
        </button>
      </div>

      <div className={styles.scene}>
        <NetworkStage
          stage={stage}
          pose={POSE}
          chips={CHIPS}
          pins={PAIR}
          marks={PAIR}
          stock={stock}
          paused={stage.reduced}
          framed
          alt="Ilustrasi Toko A dan Toko B berdampingan"
        />
      </div>

      <div className={styles.shops}>
        <Shop shop="A" day={day} onDay={pick} />
        <Shop shop="B" day={day} onDay={pick} />
      </div>
      <p className={styles.note}>
        Stok tiap akhir hari, dalam unit. Garis putus-putus adalah kapasitas rak. Angkanya data sintetis; tumpukan
        kardus 3D kira-kira sebanding, dan fotonya ilustrasi.
      </p>

      <div className={styles.link}>
        <Photo name="gudang" sizes="(max-width: 900px) 100vw, 300px" />
        <p>
          <strong>Kiriman keduanya sama: {SCENARIOS.qty} unit dari satu distributor.</strong> Toko A habis sejak H
          {EMPTY_DAY} tetapi baru dikirimi H{SHOPS.A.arrival.awal}, sedangkan Toko B yang stoknya masih banyak dikirimi
          H{SHOPS.B.arrival.awal}. Yang perlu diubah hanya gilirannya.
        </p>
        <a href="#cara-kerja">Lihat cara kerjanya</a>
      </div>
    </div>
  );
}
