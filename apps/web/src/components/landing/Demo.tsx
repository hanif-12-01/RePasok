"use client";

import { useEffect, useRef, useState } from "react";
import styles from "@/app/landing.module.css";
import { WeekStrip } from "@/components/landing/WeekStrip";
import { SCENARIOS, totals } from "@/lib/landing";

// Simulasi contoh di peramban. Tidak memanggil API atau model; angkanya dari simulator.
type Phase = "start" | "draft" | "pending" | "ready" | "committed" | "rejected" | "stale";

interface State {
  phase: Phase;
  replanned: boolean;
  approvedA: boolean;
  approvedPartner: boolean;
}

const START: State = { phase: "start", replanned: false, approvedA: false, approvedPartner: false };

const STATUS: Record<Phase, string> = {
  start: "Jadwal awal",
  draft: "Draf usulan",
  pending: "Menunggu toko",
  ready: "Siap disahkan",
  committed: "Disahkan",
  rejected: "Ditolak",
  stale: "Tidak berlaku",
};

export function Demo() {
  const [state, setState] = useState<State>(START);
  // Tombol yang ditekan sering hilang atau nonaktif; fokus dipindah ke penjelasan langkah.
  const story = useRef<HTMLDivElement>(null);
  const touched = useRef(false);
  useEffect(() => {
    if (touched.current) story.current?.focus({ preventScroll: true });
  }, [state]);
  const { phase, replanned, approvedA, approvedPartner } = state;
  const current = replanned ? SCENARIOS.cases.ac : SCENARIOS.cases.ab;
  const partner = current.partner;
  const before = totals(current, "baseline");
  const after = totals(current, "proposed");

  const go = (next: State | ((s: State) => State)) => {
    touched.current = true;
    setState(next);
  };
  const set = (patch: Partial<State>) => go((s) => ({ ...s, ...patch }));
  const approve = (who: "A" | "partner") =>
    go((s) => {
      const next = { ...s, approvedA: s.approvedA || who === "A", approvedPartner: s.approvedPartner || who === "partner" };
      return { ...next, phase: next.approvedA && next.approvedPartner ? "ready" : "pending" };
    });

  const open = phase === "draft" || phase === "pending" || phase === "ready";
  const committed = phase === "committed";
  const baseA = current.baseline.arrivalDay.a;
  const basePartner = current.baseline.arrivalDay.partner;
  const rows = [
    { label: "Toko A", arrival: committed ? basePartner : baseA, proposed: open ? basePartner : undefined },
    {
      label: `Toko ${partner}`,
      arrival: committed ? baseA : basePartner,
      proposed: open ? baseA : undefined,
    },
  ];
  // B tetap terlihat setelah pencarian ulang: jadwalnya tidak ikut berubah.
  if (replanned) {
    rows.splice(1, 0, { label: "Toko B", arrival: SCENARIOS.cases.ab.baseline.arrivalDay.partner, proposed: undefined });
  }

  return (
    <div className={styles.demo}>
      <div className={styles.demoHead}>
        <span className={styles.status} data-phase={phase}>
          {STATUS[phase]}
        </span>
        <span className={styles.synthetic}>Data sintetis · simulasi contoh</span>
        <button type="button" className={styles.linkButton} onClick={() => go(START)}>
          Ulangi dari awal
        </button>
      </div>

      <WeekStrip label="Jadwal pada simulasi" rows={rows} />

      <div className={styles.demoStory} aria-live="polite" ref={story} tabIndex={-1}>
        {phase === "start" && (
          <p>
            Toko A akan kekurangan <b>{before.shortageA} unit</b> sebelum barang tiba, sedangkan rak Toko B kelebihan{" "}
            <b>{before.excessPartner} unit</b>.
          </p>
        )}
        {open && (
          <p>
            Usulan tukar giliran A dan {partner}: kekurangan A menjadi <b>{after.shortageA}</b>, aman pada{" "}
            <b>{after.safeCount} dari 4</b> skenario keterlambatan. Jadwal belum berubah
            {phase === "draft" && ", dan kedua toko belum bisa melihatnya"}
            {phase === "pending" && `. A: ${approvedA ? "setuju" : "belum menjawab"}, ${partner}: ${approvedPartner ? "setuju" : "belum menjawab"}`}
            {phase === "ready" && ". Kedua toko setuju; distributor yang mengesahkan"}.
          </p>
        )}
        {phase === "stale" && (
          <p>
            Toko B memperbarui kebutuhan dari {SCENARIOS.cases.ab.partnerDemand} menjadi{" "}
            {SCENARIOS.cases.abAfterChange.partnerDemand} unit per hari. Karena datanya berubah, usulan A–B dan
            persetujuan A langsung tidak berlaku, lalu analisis ulang berjalan otomatis. Saat dihitung ulang, A–B tidak
            lagi lolos: bila kiriman B terlambat sehari, B kekurangan{" "}
            <b>{SCENARIOS.cases.abAfterChange.proposed.scenarios[2].shortagePartner} unit</b>.
          </p>
        )}
        {committed && (
          <p>
            Pertukaran A dan {partner} tercatat. Jumlah barang tiap toko tetap {SCENARIOS.qty} unit, hanya giliran tiba
            yang bertukar{replanned ? "; Toko B tetap pada jadwal awal" : ""}.
          </p>
        )}
        {phase === "rejected" && <p>Usulan ditolak. Kedua jadwal tetap seperti semula.</p>}
      </div>

      {phase === "pending" && !replanned && !approvedA && !approvedPartner && (
        <p className={styles.small}>Ingin melihat pencarian ulang? Setujui dulu sebagai Toko A.</p>
      )}
      <noscript>
        <p className={styles.small}>Simulasi ini memerlukan JavaScript. Angkanya ada pada tabel di bawah.</p>
      </noscript>

      <div className={styles.demoActions}>
        {phase === "start" && (
          <button type="button" className={styles.primary} onClick={() => set({ phase: "draft" })}>
            Distributor: cari jadwal aman
          </button>
        )}
        {phase === "draft" && (
          <button type="button" className={styles.primary} onClick={() => set({ phase: "pending" })}>
            Distributor: terbitkan usulan
          </button>
        )}
        {phase === "pending" && (
          <>
            <button type="button" className={styles.primary} disabled={approvedA} onClick={() => approve("A")}>
              {approvedA ? "Toko A: sudah setuju" : "Toko A: setuju"}
            </button>
            <button
              type="button"
              className={styles.primary}
              disabled={approvedPartner}
              onClick={() => approve("partner")}
            >
              Toko {partner}: {approvedPartner ? "sudah setuju" : "setuju"}
            </button>
            {!approvedA && (
              <button type="button" className={styles.secondary} onClick={() => set({ phase: "rejected" })}>
                Toko A: tolak
              </button>
            )}
            {!approvedPartner && (
              <button type="button" className={styles.secondary} onClick={() => set({ phase: "rejected" })}>
                Toko {partner}: tolak
              </button>
            )}
            {!replanned && approvedA && !approvedPartner && (
              <button type="button" className={styles.secondary} onClick={() => set({ phase: "stale" })}>
                Toko B: kebutuhan naik
              </button>
            )}
          </>
        )}
        {phase === "ready" && (
          <button type="button" className={styles.primary} onClick={() => set({ phase: "committed" })}>
            Distributor: sahkan pertukaran
          </button>
        )}
        {phase === "stale" && (
          <button
            type="button"
            className={styles.primary}
            onClick={() => go({ phase: "draft", replanned: true, approvedA: false, approvedPartner: false })}
          >
            Lihat hasil analisis ulang
          </button>
        )}
      </div>
    </div>
  );
}
