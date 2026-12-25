"use client";

// Jejak keputusan: ringkasan langkah yang dapat diperiksa, dibaca dari fixture dan keadaan demo.
import type { Decision } from "@/lib/decision";
import { SCENARIOS, totals } from "@/lib/landing";
import styles from "./decision.module.css";

const { ab, ac, abAfterChange: changed } = SCENARIOS.cases;
const { storeA } = SCENARIOS;

type Step = { title: string; result: string; tone?: "ok" | "bad" };

function steps(state: Decision): Step[] {
  const again = state.replanned || state.phase === "stale";
  const pairB = again ? changed : ab;
  const safeB = totals(pairB, "proposed").safeCount;
  const list: Step[] = [
    {
      title: "Baca kondisi stok",
      result: `A ${storeA.stock} unit, terjual ${storeA.demand} per hari. B ${pairB.partnerStock} unit, terjual ${pairB.partnerDemand} per hari. C ${ac.partnerStock} unit, terjual ${ac.partnerDemand} per hari.`,
    },
    {
      title: "Cari kandidat yang memenuhi syarat",
      result: "Toko B dan Toko C: distributor, produk, dan jumlahnya sama.",
    },
    {
      title: "Uji empat skenario",
      result: again
        ? `A–B ${changed.swapClass}, aman ${safeB}/4: B kekurangan ${changed.proposed.scenarios[2].shortagePartner} unit bila kirimannya terlambat sehari.`
        : `A–B ${ab.swapClass}, aman ${safeB}/4. A–C ${ac.swapClass}, aman ${totals(ac, "proposed").safeCount}/4.`,
      tone: again ? "bad" : "ok",
    },
  ];
  if (state.phase === "stale")
    list.push({
      title: "Batalkan usulan lama",
      result: "Usulan A–B tidak berlaku dan persetujuan Toko A dikosongkan.",
      tone: "bad",
    });
  else if (state.replanned)
    list.push(
      {
        title: "Pilih rencana",
        result: `C, ${ac.swapClass}, aman ${totals(ac, "proposed").safeCount}/4: kekurangan A tertutup dan kelebihan rak C ${totals(ac, "baseline").excessPartner} unit dicegah.`,
        tone: "ok",
      },
      { title: "Buat draf", result: "A–C, belum berlaku sampai disahkan. Persetujuan dimulai dari kosong.", tone: "ok" },
    );
  else
    list.push(
      {
        title: "Pilih rencana",
        result: `B: keduanya menutup kekurangan A, tetapi B mencegah kelebihan ${totals(ab, "baseline").excessPartner} unit, C ${totals(ac, "baseline").excessPartner} unit.`,
        tone: "ok",
      },
      { title: "Buat draf", result: "A–B, belum berlaku sampai disahkan.", tone: "ok" },
    );
  return list;
}

/** Langkah agen pada demo. Isinya mengikuti keadaan persetujuan di atasnya. */
export function Trace({ state }: { state: Decision }) {
  const { phase, replanned } = state;
  const started = phase !== "start";
  const again = replanned || phase === "stale";

  return (
    <div id="kendali-ai" className={styles.trace}>
      <div className={styles.traceHead}>
        <h3>Jejak tindakan agen</h3>
        <p>Simulasi lokal, bukan panggilan model</p>
      </div>
      {again && (
        <p className={styles.earlier}>
          Analisis pertama memilih A–B. Setelah kebutuhan Toko B naik {ab.partnerDemand} → {changed.partnerDemand} unit per
          hari, semuanya dihitung ulang.
        </p>
      )}
      {/* key: daftar langkah berganti dengan transisi pendek saat analisis diulang */}
      <ol key={`${started}-${phase === "stale"}-${replanned}`} data-started={started}>
        {steps(state).map((step, i) => (
          <li key={step.title} data-tone={started ? step.tone : undefined} style={{ animationDelay: `${i * 60}ms` }}>
            <strong>{step.title}</strong>
            <span>{started ? step.result : "Belum dijalankan"}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
