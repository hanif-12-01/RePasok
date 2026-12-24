import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import styles from "@/app/landing.module.css";
import { Demo } from "@/components/landing/Demo";
import { HeroStage } from "@/components/landing/HeroStage";
import { MobileMenu } from "@/components/landing/MobileMenu";
import { StockChart } from "@/components/landing/StockChart";
import { WeekStrip } from "@/components/landing/WeekStrip";
import { SCENARIOS, lateLabel } from "@/lib/landing";

const font = Plus_Jakarta_Sans({ subsets: ["latin"], display: "swap" });

export const metadata: Metadata = {
  title: "RePasok — Pasokan tepat waktu. Usaha terus berjalan.",
  description: "Agen AI untuk membantu toko dan distributor menyusun ulang jadwal pasokan.",
};

const REPO_URL = "https://github.com/hanif-12-01/RePasok";
const TRACE = [
  ["read_case", "Membaca pesanan Toko A, stok, dan batas perubahan"],
  ["find_candidates", "Menemukan dua pasangan setara: B dan C"],
  ["simulate_pair", "Menguji A–B pada empat skenario: lolos"],
  ["simulate_pair", "Menguji A–C pada empat skenario: lolos"],
  ["rank_candidates", "Algoritma memilih B: kekurangan A sama-sama tertutup, B mencegah kelebihan 6 unit, C hanya 4"],
  ["create_draft", "Menyimpan draf untuk ditinjau distributor"],
] as const;

const FLOW = [
  ["Draf", "Agen menemukan pasangan yang lolos. Belum ada yang berubah."],
  ["Menunggu toko", "Distributor menerbitkan. Dua pesanan ditahan, kedua toko dapat melihat dan menjawab."],
  ["Siap disahkan", "Kedua toko setuju. Satu persetujuan saja tidak cukup."],
  ["Disahkan", "Server memeriksa ulang data terbaru, lalu menukar dua jadwal sekaligus."],
] as const;

export default function LandingPage() {
  const { ab, abAfterChange } = SCENARIOS.cases;
  const { storeA, qty } = SCENARIOS;

  return (
    <div className={`${styles.page} ${font.className}`}>
      <a href="#utama" className={styles.skip}>
        Langsung ke isi
      </a>

      <header className={styles.header}>
        <div className={styles.wrap}>
          <a href="#utama" className={styles.brand}>
            RePasok
          </a>
          <nav aria-label="Navigasi utama">
            <a href="#cara-kerja">Cara kerja</a>
            <a href="#teknologi">Teknologi</a>
            <span className={styles.soon}>
              Masuk <small>segera</small>
            </span>
          </nav>
          <MobileMenu />
          <a href="#coba" className={styles.primary}>
            Coba demo
          </a>
        </div>
      </header>

      <main id="utama">
        <div className={styles.heroShell}>
          <section className={styles.hero} aria-labelledby="judul">
            <div className={`${styles.wrap} ${styles.heroText}`}>
              <div className={styles.heroCopy}>
                <h1 id="judul">
                  Pasokan tepat waktu. <span>Usaha terus berjalan.</span>
                </h1>
                <p className={styles.lead}>
                  Agen AI untuk membantu toko dan distributor menyusun ulang jadwal pasokan.
                </p>
                <div className={styles.actions}>
                  <a href="#coba" className={styles.primary}>
                    Coba demo
                  </a>
                  <a href="#cara-kerja" className={styles.secondary}>
                    Pelajari cara kerja
                  </a>
                </div>
                <p className={styles.note}>
                  Contoh data sintetis. Usulan jadwal belum disahkan.
                </p>
              </div>
            </div>
            <HeroStage />
          </section>
        </div>

        <section id="masalah" className={`${styles.wrap} ${styles.section}`} aria-labelledby="judul-masalah">
          <h2 id="judul-masalah">Ketika jadwal tidak sesuai kebutuhan toko.</h2>
          <p className={styles.intro}>
            Contoh data sintetis: dua toko memesan barang yang sama, masing-masing {qty} unit. Yang paling cepat habis
            justru menerima paling belakang.
          </p>
          <div className={styles.split}>
            <article className={styles.storeCard}>
              <img src="/landing/store-a-low.webp" alt="Rak Toko A yang hampir kosong." width={1200} height={900} loading="lazy" />
              <h3>Toko A: stok menipis</h3>
              <p className={styles.chip}>Jadwal: tiba hari ke-{ab.baseline.arrivalDay.a}</p>
              <p>
                Stok {storeA.stock} dari {storeA.capacity} unit, terjual {storeA.demand} per hari.
              </p>
              <p className={styles.critical}>
                Diperkirakan {ab.baseline.scenarios[0].shortageA} unit permintaan tak terpenuhi dalam 7 hari
              </p>
            </article>
            <article className={styles.storeCard}>
              <img src="/landing/store-b-stocked.webp" alt="Rak Toko B yang masih penuh." width={1200} height={900} loading="lazy" />
              <h3>Toko B: masih cukup</h3>
              <p className={styles.chip}>Jadwal: tiba hari ke-{ab.baseline.arrivalDay.partner}</p>
              <p>
                Stok {ab.partnerStock} dari {ab.partnerCapacity} unit, terjual {ab.partnerDemand} per hari.
              </p>
              <p className={styles.warning}>
                Diperkirakan rak kelebihan {ab.baseline.scenarios[0].excessPartner} unit saat kiriman tiba
              </p>
            </article>
          </div>
          <a href="#cara-kerja" className={styles.more}>
            Pahami solusinya
          </a>
        </section>

        <section id="cara-kerja" className={`${styles.wrap} ${styles.section}`} aria-labelledby="judul-solusi">
          <h2 id="judul-solusi">Jadwal bisa berubah, tetapi keputusan harus tepat.</h2>
          <p className={styles.intro}>
            RePasok membandingkan jadwal saat ini dengan jadwal yang ditukar. Barang tidak berpindah antar toko: yang
            bertukar hanya giliran tiba.
          </p>
          <div className={styles.compare}>
            <div>
              <h3>Sekarang</h3>
              <WeekStrip
                label="Jadwal sekarang"
                rows={[
                  { label: "Toko A", arrival: ab.baseline.arrivalDay.a },
                  { label: "Toko B", arrival: ab.baseline.arrivalDay.partner },
                ]}
              />
            </div>
            <div>
              <h3>Jika ditukar</h3>
              <WeekStrip
                label="Jadwal jika ditukar"
                rows={[
                  { label: "Toko A", arrival: ab.proposed.arrivalDay.a },
                  { label: "Toko B", arrival: ab.proposed.arrivalDay.partner },
                ]}
              />
            </div>
          </div>
          <div className={styles.split}>
            <StockChart store="A" capacity={storeA.capacity} before={ab.baseline.closing.a} after={ab.proposed.closing.a} />
            <StockChart
              store="B"
              capacity={ab.partnerCapacity}
              before={ab.baseline.closing.partner}
              after={ab.proposed.closing.partner}
            />
          </div>
          <a href="#teknologi" className={styles.more}>
            Lihat proses agen
          </a>
        </section>

        <section id="teknologi" className={styles.dark} aria-labelledby="judul-teknologi">
          <div className={`${styles.wrap} ${styles.section}`}>
            <h2 id="judul-teknologi">Agen yang menganalisis, bukan sekadar menjawab.</h2>
            <div className={styles.split}>
              <div>
                <h3>Contoh urutan kerja agen</h3>
                <ol className={styles.trace}>
                  {TRACE.map(([tool, text], i) => (
                    <li key={i}>
                      <code>{tool}</code>
                      <span>{text}</span>
                    </li>
                  ))}
                </ol>
                <p className={styles.small}>
                  Ilustrasi alur sesuai batas tahap di server, bukan rekaman model. Belum diuji dengan Gemini secara
                  langsung.
                </p>
              </div>
              <div>
                <h3>Saat data berubah</h3>
                <p>
                  Setelah Toko A setuju, Toko B memperbarui kebutuhan dari {ab.partnerDemand} menjadi{" "}
                  {abAfterChange.partnerDemand} unit per hari. Karena datanya berubah, usulan A–B langsung tidak berlaku.
                  Saat dihitung ulang, A–B tidak lagi lolos: bila kiriman B terlambat sehari, B kekurangan{" "}
                  {abAfterChange.proposed.scenarios[2].shortagePartner} unit.
                </p>
                <p>Analisis ulang berjalan otomatis dan mengusulkan A–C. Persetujuan harus diberikan lagi dari awal.</p>
                <dl className={styles.roles}>
                  <dt>Model AI</dt>
                  <dd>Memanggil alat penyelidikan dalam batas yang diatur server</dd>
                  <dt>Algoritma</dt>
                  <dd>Menghitung stok, kapasitas, dan risiko terlambat</dd>
                  <dt>Manusia</dt>
                  <dd>Menyetujui atau menolak</dd>
                  <dt>Server</dt>
                  <dd>Memeriksa ulang sebelum jadwal diubah</dd>
                </dl>
              </div>
            </div>
            <a href="#persetujuan" className={styles.more}>
              Tinjau alur
            </a>
          </div>
        </section>

        <section id="persetujuan" className={`${styles.wrap} ${styles.section}`} aria-labelledby="judul-hitl">
          <h2 id="judul-hitl">Manusia tetap memegang keputusan.</h2>
          <p className={styles.intro}>Dua toko menyetujui untuk dirinya sendiri. Distributor mengesahkan terakhir.</p>
          <ol className={styles.flow}>
            {FLOW.map(([title, text]) => (
              <li key={title}>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
          <p className={styles.small}>
            Usulan berhenti tanpa mengubah jadwal bila ditolak, melewati batas waktu, atau data sumbernya berubah.
          </p>
          <a href="#coba" className={styles.more}>
            Coba skenario
          </a>
        </section>

        <section id="coba" className={`${styles.wrap} ${styles.section}`} aria-labelledby="judul-dampak">
          <h2 id="judul-dampak">Efek perubahan jadwal dapat diperiksa.</h2>
          <p className={styles.intro}>
            Coba perankan distributor dan toko. Demo ini berjalan di peramban dengan data sintetis, bukan aplikasi penuh.
          </p>
          <Demo />
          <div className={styles.tableWrap} role="region" aria-label="Tabel skenario keterlambatan" tabIndex={0}>
            <table className={styles.scenarioTable}>
              <caption>Empat skenario keterlambatan A–B, saat kebutuhan B masih {ab.partnerDemand} per hari</caption>
              <thead>
                <tr>
                  <th scope="col">Skenario</th>
                  <th scope="col">Kekurangan A, awal</th>
                  <th scope="col">Kekurangan A, usulan</th>
                  <th scope="col">Kekurangan B, usulan</th>
                  <th scope="col">Kelebihan B, awal</th>
                  <th scope="col">Kelebihan B, usulan</th>
                </tr>
              </thead>
              <tbody>
                {ab.proposed.scenarios.map((s, i) => (
                  <tr key={i}>
                    <th scope="row">{lateLabel(s.lateA, s.latePartner, "B")}</th>
                    <td>{ab.baseline.scenarios[i].shortageA}</td>
                    <td>{s.shortageA}</td>
                    <td>{s.shortagePartner}</td>
                    <td>{ab.baseline.scenarios[i].excessPartner}</td>
                    <td>{s.excessPartner}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className={styles.small}>
            Satuan unit, horizon tujuh hari. Contoh sintetis, bukan data pelanggan dan bukan jaminan penghematan.
          </p>
        </section>

        <section className={`${styles.wrap} ${styles.section}`} aria-labelledby="judul-produk">
          <h2 id="judul-produk">Pantau stok, tinjau usulan, sahkan jadwal.</h2>
          <div className={styles.cards}>
            <article>
              <h3>Toko</h3>
              <p>Mencatat stok dan kebutuhan harian, melihat dampak jadwal baru untuk tokonya sendiri, lalu memutuskan.</p>
            </article>
            <article>
              <h3>Distributor</h3>
              <p>Melihat pesanan, menjalankan analisis, menerbitkan usulan, dan mengesahkan.</p>
            </article>
            <article>
              <h3>Riwayat</h3>
              <p>Siapa memutuskan apa dan kapan, serta jadwal sebelum dan sesudah, sesuai hak akses.</p>
            </article>
          </div>
          <p className={styles.small}>
            Aturan di atas sudah berjalan di API. Antarmuka aplikasinya masih dikerjakan, jadi belum ada tangkapan layar.
          </p>
        </section>
      </main>

      <footer className={styles.footer}>
        <div className={styles.wrap}>
          <h2>Jelajahi RePasok.</h2>
          <div className={styles.actions}>
            <a href="#coba" className={styles.primary}>
              Coba demo
            </a>
            <a href={REPO_URL} className={styles.secondary} rel="noreferrer">
              Lihat kode di GitHub
            </a>
            <span className={styles.soon}>
              Masuk <small>segera</small>
            </span>
          </div>
          <p className={styles.small}>
            RePasok 1.0, proyek untuk GDGoC IPB Software Development Tech League 2026. Bukan jasa kurir dan tidak
            mengubah jadwal secara otomatis.
          </p>
        </div>
      </footer>
    </div>
  );
}
