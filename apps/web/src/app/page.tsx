import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import styles from "@/app/landing.module.css";
import { DecisionDemo } from "@/components/landing/DecisionDemo";
import { GuidedSupplyTour } from "@/components/landing/GuidedSupplyTour";
import hero from "@/components/landing/hero.module.css";
import HeroExperience from "@/components/landing/HeroExperience";
import { ProblemNarrative } from "@/components/landing/ProblemNarrative";
import { ScheduleLab } from "@/components/landing/ScheduleLab";
import { SiteHeader } from "@/components/landing/SiteHeader";
import { SCENARIOS, totals } from "@/lib/landing";

const font = Plus_Jakarta_Sans({ subsets: ["latin"], display: "swap" });

export const metadata: Metadata = {
  title: "RePasok: barang tiba sebelum rak kosong",
  description:
    "RePasok membantu toko dan distributor menemukan jadwal pasokan yang lebih aman. Agen mengusulkan, manusia memutuskan.",
};

const REPO_URL = "https://github.com/hanif-12-01/RePasok";

export default function LandingPage() {
  const { ab } = SCENARIOS.cases;
  const before = totals(ab, "baseline");
  const after = totals(ab, "proposed");

  return (
    <div className={`${styles.page} ${font.className}`}>
      <a href="#utama" className={styles.skip}>
        Langsung ke isi
      </a>

      <SiteHeader />

      <main id="utama">
        <div className={hero.band} id="atas" data-surface="dark">
          <section className={hero.hero} aria-labelledby="judul">
            <div className={hero.copy}>
              <h1 id="judul">
                Barang harus tiba <span>sebelum rak kosong.</span>
              </h1>
              <p>
                RePasok membantu toko dan distributor menemukan jadwal pasokan yang lebih aman berdasarkan kondisi
                stok, kebutuhan penjualan, dan kapasitas penyimpanan.
              </p>
              <div className={hero.actions}>
                <a href="#coba">Coba simulasi</a>
                <a href="#cara-kerja">Lihat cara kerja</a>
              </div>
            </div>
            <HeroExperience />
          </section>
        </div>

        <section
          id="masalah"
          className={styles.section}
          data-surface="light"
          aria-labelledby="judul-masalah"
        >
          <div className={styles.wrap}>
            <header className={styles.head}>
              <h2 id="judul-masalah">Dua toko. Dua kebutuhan. Satu jadwal yang perlu diperiksa.</h2>
              <p>
                Saat persediaan dan pengiriman tidak selaras, satu toko dapat kehabisan produk sementara toko lain
                menerima lebih cepat dari kebutuhannya.
              </p>
            </header>
            <ProblemNarrative />
          </div>
        </section>

        <section
          id="cara-kerja"
          className={styles.section}
          data-surface="dark"
          aria-labelledby="judul-cara"
        >
          <div className={styles.wrap}>
            <header className={styles.head}>
              <h2 id="judul-cara">Dari masalah stok menjadi rencana yang dapat disetujui.</h2>
              <p>Empat langkah, dari risiko yang terdeteksi sampai draf yang menunggu keputusan manusia.</p>
            </header>
            <GuidedSupplyTour />
          </div>
        </section>

        <section id="simulasi" className={styles.section} data-surface="light" aria-labelledby="judul-simulasi">
          <div className={styles.wrap}>
            <header className={styles.head}>
              <h2 id="judul-simulasi">Buktikan jadwal mana yang lebih aman.</h2>
              <p>Bandingkan dua rencana pengiriman selama tujuh hari.</p>
            </header>
            <ScheduleLab />
          </div>
        </section>

        <DecisionDemo />

        <section
          className={`${styles.section} ${styles.closing}`}
          data-surface="dark"
          aria-labelledby="judul-penutup"
        >
          <div className={styles.wrap}>
            <header className={styles.head}>
              <h2 id="judul-penutup">Giliran yang tepat, tanpa menambah barang.</h2>
              <p>
                Pada skenario sintetis ini, menukar giliran A dan B memberi hasil berikut. Ini hitungan simulasi, bukan
                dampak di lapangan.
              </p>
            </header>
            <dl className={styles.results}>
              <div>
                <dt>unit permintaan Toko A tak terpenuhi, bila tepat waktu</dt>
                <dd>
                  <s>{before.shortageA} →</s> {after.shortageA}
                </dd>
              </div>
              <div>
                <dt>unit melebihi rak Toko B, bila tepat waktu</dt>
                <dd>
                  <s>{before.excessPartner} →</s> {after.excessPartner}
                </dd>
              </div>
              <div>
                <dt>skenario keterlambatan yang tetap aman</dt>
                <dd>
                  {after.safeCount}/{ab.proposed.scenarios.length}
                </dd>
              </div>
            </dl>
            <figure className={styles.wide}>
              <img
                src="/landing/v3/closing.webp"
                alt="Ilustrasi kendaraan distributor berhenti di depan Toko A, dengan rak ketiga toko terisi dan gudang di belakang"
                width={2000}
                height={1080}
                loading="lazy"
              />
              <figcaption>Ilustrasi sesudah pertukaran disahkan dalam simulasi</figcaption>
            </figure>
            <div className={styles.actions}>
              <a href="#coba">Coba simulasi</a>
              <a href={REPO_URL} rel="noreferrer">
                Lihat repositori
              </a>
            </div>
          </div>
        </section>
      </main>

      <footer className={styles.footer}>
        <div className={styles.wrap}>
          <div>
            <strong>RePasok</strong>
            <p>
              Prototipe untuk GDGoC IPB Software Development Tech League 2026. Halaman ini memakai data sintetis; layar
              aplikasinya masih dikerjakan.
            </p>
          </div>
          <nav aria-label="Navigasi bawah">
            <a href="#masalah">Tantangan</a>
            <a href="#cara-kerja">Cara kerja</a>
            <a href="#simulasi">Simulasi</a>
            <a href="#kendali-ai">Kendali AI</a>
            <a href="#coba">Persetujuan</a>
            <a href={REPO_URL} rel="noreferrer">
              Repositori
            </a>
          </nav>
        </div>
      </footer>
    </div>
  );
}
