"use client";

// Jejak keputusan: ringkasan langkah yang dapat diperiksa, dibaca dari fixture dan keadaan demo.
import { can, type Action, type Decision } from "@/lib/decision";
import { SCENARIOS, totals } from "@/lib/landing";
import { CheckIcon, WarnIcon } from "./icons";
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
      { title: "Buat draf", result: "A–C, belum berlaku. Persetujuan dimulai dari kosong.", tone: "ok" },
    );
  else
    list.push(
      {
        title: "Pilih rencana",
        result: `B: keduanya menutup kekurangan A, tetapi B mencegah kelebihan ${totals(ab, "baseline").excessPartner} unit, C ${totals(ac, "baseline").excessPartner} unit.`,
        tone: "ok",
      },
      { title: "Buat draf", result: "A–B, belum berlaku. Menunggu distributor menerbitkan.", tone: "ok" },
    );
  return list;
}

function Candidate({ pair, picked, dropped }: { pair: typeof ab; picked: boolean; dropped: boolean }) {
  const safe = totals(pair, "proposed").safeCount;
  return (
    <li data-picked={picked} data-dropped={dropped}>
      <h4>Toko {pair.partner}</h4>
      <dl>
        <div>
          <dt>Kebutuhan</dt>
          <dd>{pair.partnerDemand} unit/hari</dd>
        </div>
        <div>
          <dt>Kelebihan rak dicegah</dt>
          <dd>{totals(pair, "baseline").excessPartner - totals(pair, "proposed").excessPartner} unit</dd>
        </div>
        <div>
          <dt>Skenario aman</dt>
          <dd>{safe} dari 4</dd>
        </div>
      </dl>
      <p className={styles.verdict} data-ok={pair.swapClass === "PASS"}>
        {pair.swapClass === "PASS" ? <CheckIcon /> : <WarnIcon />}
        {pair.swapClass === "PASS" ? "PASS · memenuhi syarat" : "FRAGILE · rapuh bila terlambat"}
      </p>
    </li>
  );
}

export function Trace({ state, act }: { state: Decision; act: (action: Action) => void }) {
  const { phase, replanned } = state;
  const started = phase !== "start";
  const stale = phase === "stale";
  const again = replanned || stale;
  const all = steps(state);
  const picked = replanned ? 1 : 0;

  return (
    <section id="kendali-ai" className={styles.agent} aria-labelledby="judul-ai" data-surface="light">
      <div className={styles.wrap}>
        <header className={styles.head}>
          <h2 id="judul-ai">Ketika keadaan berubah, rencana harus diuji ulang.</h2>
          <p>
            Agen memilih langkah penyelidikan. Hitungan stok dan syarat pertukaran dikerjakan aturan tetap, dan
            keputusannya ada pada manusia.
          </p>
        </header>

        <div className={styles.workspace}>
          <div className={styles.trace}>
            <div className={styles.traceHead}>
              <h3>Jejak keputusan</h3>
              <p>Ilustrasi jejak alat · Simulasi lokal</p>
            </div>
            {again && (
              <p className={styles.earlier}>
                Analisis pertama memilih A–B. Setelah kebutuhan Toko B naik {ab.partnerDemand} → {changed.partnerDemand}{" "}
                unit per hari, semuanya dihitung ulang.
              </p>
            )}
            {/* key: daftar langkah berganti dengan transisi pendek saat analisis diulang */}
            <ol key={`${started}-${phase === "stale"}-${replanned}`} data-started={started}>
              {all.map((step, i) => (
                <li key={step.title} data-tone={started ? step.tone : undefined} style={{ animationDelay: `${i * 60}ms` }}>
                  <strong>{step.title}</strong>
                  <span>{started ? step.result : "Belum dijalankan"}</span>
                </li>
              ))}
            </ol>
          </div>

          <div className={styles.side}>
            <h3>Kandidat pasangan Toko A</h3>
            <div className={styles.candidates} data-started={started}>
              <ul>
                <Candidate pair={again ? changed : ab} picked={started && !again} dropped={again} />
                <Candidate pair={ac} picked={replanned} dropped={false} />
              </ul>
              {!started && <p className={styles.empty}>Belum ada draf</p>}
              {started && (
                <p className={styles.draft} data-stale={stale} style={{ transform: `translateX(${picked * 100}%)` }}>
                  <b>{stale ? "Tidak berlaku" : phase === "draft" ? "Draf" : phase === "committed" ? "Disahkan" : phase === "rejected" ? "Ditolak" : "Diajukan"}</b>
                  A–{replanned ? "C" : "B"}
                </p>
              )}
            </div>

            <div className={styles.next}>
              {phase === "start" && (
                <>
                  <p>Jalankan contoh analisisnya. Hasilnya hanya draf.</p>
                  <button type="button" className={styles.primary} onClick={() => act({ type: "find" })} data-js>
                    Cari jadwal aman
                  </button>
                </>
              )}
              {phase === "draft" && (
                <>
                  <p>Draf A–{replanned ? "C" : "B"} siap ditinjau distributor. Belum ada jadwal yang berubah.</p>
                  <button type="button" className={styles.primary} onClick={() => act({ type: "publish" })} data-js>
                    Terbitkan usulan
                  </button>
                </>
              )}
              {phase === "pending" && !state.approvedA && !replanned && (
                <>
                  <p>Setujui sebagai Toko A, lalu lihat apa yang terjadi bila datanya berubah.</p>
                  <button
                    type="button"
                    className={styles.primary}
                    onClick={() => act({ type: "approve", who: "A" })}
                    data-js
                  >
                    Setujui sebagai Toko A
                  </button>
                </>
              )}
              {can(state, { type: "raiseDemand" }) && (
                <>
                  <p>Toko A sudah setuju. Sekarang ubah kebutuhan Toko B sebelum disahkan.</p>
                  <button type="button" className={styles.primary} onClick={() => act({ type: "raiseDemand" })} data-js>
                    Kebutuhan Toko B naik ({ab.partnerDemand} → {changed.partnerDemand})
                  </button>
                </>
              )}
              {stale && (
                <>
                  <p>Usulan A–B berhenti di sini. Agen menguji ulang kandidat dengan data terbaru.</p>
                  <button type="button" className={styles.primary} onClick={() => act({ type: "replan" })} data-js>
                    Lihat hasil analisis ulang
                  </button>
                </>
              )}
              {((replanned && (phase === "pending" || phase === "ready")) ||
                phase === "committed" ||
                phase === "rejected") && (
                <p>
                  {phase === "committed"
                    ? "Sudah disahkan distributor dalam simulasi."
                    : phase === "rejected"
                      ? "Usulan ditolak, jadwal tetap yang lama."
                      : `Usulan A–C menunggu Toko A, Toko C, dan distributor.`}
                </p>
              )}
              <a href="#coba">Buka proses persetujuan</a>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
