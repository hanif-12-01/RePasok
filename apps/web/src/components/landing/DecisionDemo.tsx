"use client";

// Dua bagian halaman yang memakai satu keadaan: jejak keputusan (#kendali-ai) dan persetujuan (#coba).
import { useEffect, useMemo, useReducer, useRef, useState, type ReactNode } from "react";

import { Trace } from "./Trace";
import { NetworkStage } from "./NetworkStage";
import { WeekStrip, type WeekRow } from "./WeekStrip";
import { CheckIcon, WarnIcon } from "./icons";
import styles from "./decision.module.css";
import { HOME, type Chips, type NodeId, type Trip } from "./network";
import stageStyles from "./stage.module.css";
import { useStage } from "./useStage";
import { START, can, currentCase, decide, officialDays, proposedDays } from "@/lib/decision";
import type { Action, Approver, Decision, Phase } from "@/lib/decision";
import { SCENARIOS, SHOPS, totals } from "@/lib/landing";

const { ab, abAfterChange: changed } = SCENARIOS.cases;
const STATUS: Record<Phase, string> = {
  start: "Belum ada usulan",
  draft: "Draf",
  pending: "Menunggu toko",
  ready: "Siap disahkan",
  committed: "Disahkan",
  rejected: "Ditolak",
  stale: "Tidak berlaku",
};
const STEPS: Phase[] = ["draft", "pending", "ready", "committed"];
const ARRIVED = { at: "A" as const, blend: 0.8, zoom: 1.55 };

/** Penjelasan keadaan sekarang; dibacakan pembaca layar setiap berubah. */
function Story({ state }: { state: Decision }) {
  const now = currentCase(state);
  const before = totals(now, "baseline");
  const after = totals(now, "proposed");
  switch (state.phase) {
    case "start":
      return (
        <>
          Toko A akan kekurangan <b>{before.shortageA} unit</b>, sedangkan rak Toko B kelebihan{" "}
          <b>{before.excessPartner} unit</b>. Mulai sebagai distributor.
        </>
      );
    case "draft":
      return (
        <>
          {state.replanned && <>Dengan data baru, </>}A dan {now.partner} diusulkan bertukar giliran: kekurangan A{" "}
          {before.shortageA} menjadi <b>{after.shortageA}</b>, aman pada <b>{after.safeCount} dari 4</b> skenario.
          Jadwal belum berubah dan toko belum melihatnya.
          {state.replanned && " Persetujuan yang lama tidak dipakai lagi."}
        </>
      );
    case "pending":
      return state.approvedA || state.approvedPartner ? (
        <>
          Baru satu toko yang setuju, jadi distributor belum bisa mengesahkan. Jadwal lama tetap berlaku.
        </>
      ) : (
        <>Kedua toko sudah melihat usulan dan masing-masing menjawab untuk dirinya sendiri.</>
      );
    case "ready":
      return <>Kedua toko setuju. Jadwal tetap yang lama sampai distributor mengesahkan.</>;
    case "stale":
      return (
        <>
          Kebutuhan Toko B naik dari {ab.partnerDemand} menjadi {changed.partnerDemand} unit per hari. Usulan A–B kini
          hanya aman pada <b>{totals(changed, "proposed").safeCount} dari 4</b> skenario: bila kiriman B terlambat
          sehari, B kekurangan <b>{changed.proposed.scenarios[2].shortagePartner} unit</b>. Persetujuan Toko A ikut
          batal.
        </>
      );
    case "rejected":
      return (
        <>
          Toko {state.rejectedBy === "A" ? "A" : now.partner} menolak. Tidak ada yang berubah: kedua jadwal tetap seperti
          semula.
        </>
      );
    case "committed":
      return (
        <>
          Pertukaran A dan {now.partner} tercatat dalam simulasi. Jumlah kiriman tiap toko tetap {SCENARIOS.qty} unit,
          hanya giliran tiba yang bertukar{state.replanned ? "; Toko B tetap pada jadwal awal" : ""}.
        </>
      );
  }
}

function Gate({ name, status, tone, children }: { name: string; status: string; tone?: string; children?: ReactNode }) {
  return (
    <li className={styles.gate} data-tone={tone}>
      <h3>{name}</h3>
      <p>
        {tone === "ok" && <CheckIcon />}
        {tone === "bad" && <WarnIcon />}
        {status}
      </p>
      <div data-js>{children}</div>
    </li>
  );
}

export function DecisionDemo() {
  const [state, dispatch] = useReducer(decide, START);
  const [trip, setTrip] = useState<Trip>("dock");
  const stage = useStage("demo");
  const story = useRef<HTMLDivElement>(null);
  const { phase, replanned } = state;
  const now = currentCase(state);
  const partner = now.partner as "B" | "C";

  // Tombol yang ditekan di bagian persetujuan sering hilang; fokus dipindah ke penjelasannya.
  const moveFocus = useRef(false);
  useEffect(() => {
    if (!moveFocus.current) return;
    moveFocus.current = false;
    story.current?.focus({ preventScroll: true });
  }, [state]);

  function act(action: Action, focus = true) {
    if (!can(state, action)) return;
    moveFocus.current = focus;
    dispatch(action);
    if (action.type === "reset") setTrip("dock");
    if (action.type === "commit") {
      setTrip("go");
      stage.ref.current?.scrollIntoView({ behavior: stage.reduced ? "auto" : "smooth", block: "nearest" });
    }
  }

  const official = officialDays(state);
  const proposed = proposedDays(state);
  const chips = useMemo<Chips>(() => {
    const days = officialDays(state);
    const first = officialDays(START);
    return Object.fromEntries(
      (["A", "B", "C"] as const).map((id) => [id, { day: days[id], was: days[id] === first[id] ? undefined : first[id] }]),
    );
  }, [state]);
  const pair = useMemo<NodeId[]>(() => ["A", partner], [partner]);
  const live = proposed !== null;
  const stock = useMemo(
    () =>
      trip === "arrived"
        ? { A: { units: SHOPS.A.closing.usulan[SHOPS.A.arrival.usulan - 1], capacity: SHOPS.A.capacity } }
        : undefined,
    [trip],
  );

  const officialRows: WeekRow[] = (["A", "B", "C"] as const).map((id) => ({
    label: `Toko ${id}`,
    day: official[id],
    was: officialDays(START)[id],
  }));
  const proposedRows: WeekRow[] = (["A", partner] as const).map((id) => ({
    label: `Toko ${id}`,
    day: proposed?.[id] ?? official[id],
    was: official[id],
    draft: true,
  }));

  function shopGate(who: Approver) {
    const name = who === "A" ? "Toko A" : `Toko ${partner}`;
    const done = who === "A" ? state.approvedA : state.approvedPartner;
    const [status, tone] = ((): [string, string?] => {
      if (phase === "start") return ["Belum ada yang perlu dijawab"];
      if (phase === "draft") return ["Belum bisa melihat draf"];
      if (phase === "stale") return [who === "A" ? "Persetujuan batal" : "Kebutuhan berubah", "bad"];
      if (phase === "rejected") return state.rejectedBy === who ? ["Menolak", "bad"] : ["Tidak perlu menjawab"];
      return done || phase === "committed" ? ["Setuju", "ok"] : ["Menunggu jawaban", "wait"];
    })();
    return (
      <Gate name={name} status={status} tone={tone}>
        {can(state, { type: "approve", who }) && (
          <>
            <button type="button" className={styles.primary} onClick={() => act({ type: "approve", who })}>
              {name}: setuju
            </button>
            <button type="button" onClick={() => act({ type: "reject", who })}>
              {name}: tolak
            </button>
          </>
        )}
        {who === "partner" && can(state, { type: "raiseDemand" }) && (
          <button type="button" onClick={() => act({ type: "raiseDemand" })}>
            Kebutuhan Toko B naik
          </button>
        )}
      </Gate>
    );
  }

  const waiting = [!state.approvedA && "Toko A", !state.approvedPartner && `Toko ${partner}`].filter(Boolean).join(" dan ");
  const distributor: [string, string?] =
    phase === "committed"
      ? ["Sudah mengesahkan", "ok"]
      : phase === "ready"
        ? ["Bisa mengesahkan", "wait"]
        : phase === "pending"
          ? [`Menunggu ${waiting}`]
          : phase === "draft"
            ? ["Meninjau draf", "wait"]
            : phase === "start"
              ? ["Bisa memulai analisis", "wait"]
              : ["Tidak ada yang bisa disahkan"];

  return (
    <>
      <Trace state={state} act={(action) => act(action, false)} />

      <section id="coba" className={styles.approval} aria-labelledby="judul-coba" data-surface="light">
        <div className={styles.wrap}>
          <header className={styles.head}>
            <h2 id="judul-coba">Usulan AI bukan keputusan akhir.</h2>
            <p>
              Coba perankan dua toko dan distributor. Simulasi ini berjalan di peramban dengan data sintetis; tidak ada
              jadwal sungguhan yang berubah.
            </p>
          </header>

          <noscript>
            <p>Bagian ini memerlukan JavaScript. Hasil hitungannya ada pada tabel simulasi di atas.</p>
          </noscript>

          <div className={styles.statusBar} data-phase={phase}>
            <strong>{STATUS[phase]}</strong>
            <ol aria-label="Tahap usulan">
              {STEPS.map((step, i) => (
                <li
                  key={step}
                  data-done={STEPS.indexOf(phase) >= i}
                  aria-current={step === phase ? "step" : undefined}
                >
                  {STATUS[step]}
                </li>
              ))}
            </ol>
            {can(state, { type: "reset" }) && (
              <button type="button" onClick={() => act({ type: "reset" })}>
                Ulangi dari awal
              </button>
            )}
          </div>

          <div className={styles.story} aria-live="polite" ref={story} tabIndex={-1}>
            <p>
              <Story state={state} />
            </p>
          </div>

          <ul className={styles.gates}>
            {shopGate("A")}
            {shopGate("partner")}
            <Gate name="Distributor" status={distributor[0]} tone={distributor[1]}>
              {phase === "start" && (
                <button type="button" className={styles.primary} onClick={() => act({ type: "find" })}>
                  Distributor: cari jadwal aman
                </button>
              )}
              {phase === "draft" && (
                <button type="button" className={styles.primary} onClick={() => act({ type: "publish" })}>
                  Distributor: terbitkan usulan
                </button>
              )}
              {(phase === "pending" || phase === "ready") && (
                <button
                  type="button"
                  className={styles.primary}
                  disabled={!can(state, { type: "commit" })}
                  onClick={() => act({ type: "commit" })}
                >
                  Distributor: sahkan pertukaran
                </button>
              )}
              {phase === "stale" && (
                <button type="button" className={styles.primary} onClick={() => act({ type: "replan" })}>
                  Lihat hasil analisis ulang
                </button>
              )}
            </Gate>
          </ul>

          <div className={styles.result}>
            <div>
              <NetworkStage
                stage={stage}
                pose={trip === "arrived" ? ARRIVED : HOME}
                chips={chips}
                marks={live || phase === "committed" ? pair : undefined}
                routes={live ? pair : undefined}
                stock={stock}
                trip={trip}
                onTripEnd={() => setTrip((t) => (t === "go" ? "arrived" : t))}
                paused={stage.reduced}
                framed
                alt="Ilustrasi gudang, tiga toko, dan kendaraan distributor"
              >
                <p className={stageStyles.badge} data-phase={phase}>
                  {phase === "committed" ? "Disahkan dalam simulasi" : "Kendaraan belum berangkat"}
                </p>
              </NetworkStage>
              <p className={styles.caption} role="status">
                {trip === "dock"
                  ? "Hari pada label adalah jadwal resmi di simulasi ini. Garis putus-putus adalah alur informasi, bukan rute barang."
                  : trip === "go"
                    ? "Ilustrasi: kendaraan berangkat dari gudang menuju Toko A."
                    : `Ilustrasi: giliran H${official.A} sampai di Toko A. Stok akhir harinya ${stock?.A.units} dari ${SHOPS.A.capacity} unit menurut simulasi.`}
              </p>
            </div>
            <div className={styles.calendars}>
              <section aria-labelledby="kalender-resmi">
                <h3 id="kalender-resmi">Jadwal resmi di simulasi</h3>
                <WeekStrip label="Jadwal resmi di simulasi" rows={officialRows} />
              </section>
              <section aria-labelledby="kalender-usulan" data-empty={!live}>
                <h3 id="kalender-usulan">Usulan, belum berlaku</h3>
                {live ? (
                  <WeekStrip label="Usulan yang belum berlaku" rows={proposedRows} />
                ) : (
                  <p className={styles.none}>
                    {phase === "committed"
                      ? "Tidak ada usulan terbuka. Pertukaran terakhir sudah masuk jadwal resmi."
                      : phase === "stale"
                        ? "Usulan A–B tidak berlaku lagi."
                        : phase === "rejected"
                          ? "Usulan ditolak."
                          : "Belum ada usulan."}
                  </p>
                )}
              </section>
              <p className={styles.caption}>
                {replanned && phase !== "committed" && "Toko B tetap pada jadwal awalnya. "}
                Kiriman tiap toko tetap {SCENARIOS.qty} unit; barang tidak dipindahkan antartoko.
              </p>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
