import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import { Fragment } from "react";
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

/** Pembuat model 3D berlisensi CC BY 4.0; lisensinya mewajibkan nama ini tampil. Rincian: docs/landing-aset.md. */
const MODEL_CREDITS = [
  ["Daniel Zhabotinsky", "https://sketchfab.com/3d-models/90-light-commercial-truck-low-poly-model-663a0953c038434a918cb85725c88ffa"],
  ["NotAnotherApocalypticCo.", "https://sketchfab.com/3d-models/set-of-cardboard-boxes-8986ba512f704ac5b253286a0d1ad8bb"],
  ["Gamefruit", "https://sketchfab.com/3d-models/gas-bottles-set-d671d93577b546b3bc8eda586ee75b31"],
  ["Erroratten", "https://sketchfab.com/3d-models/wooden-pallets-dba5c00928cd400796d9f6fffdd724b3"],
  ["louis-muir", "https://sketchfab.com/3d-models/platform-trolley-fcedc57affa34dba9870cefd9668e8fe"],
  ["ArneDC", "https://sketchfab.com/3d-models/lowpoly-fruit-seller-set-bangkok-cityscene-3020e2e3f8b442c6b34cc93a1d8a51e3"],
  ["stealth86", "https://sketchfab.com/3d-models/mango-tree-4b186052228d43d8b3fbb63213677de8"],
] as const;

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
            <p>
              Gambar 3D memakai model karya{" "}
              {MODEL_CREDITS.map(([name, href], i) => (
                <Fragment key={name}>
                  {i > 0 && ", "}
                  <a href={href} rel="noreferrer">
                    {name}
                  </a>
                </Fragment>
              ))}{" "}
              (
              <a href="https://creativecommons.org/licenses/by/4.0/" rel="noreferrer">
                CC BY 4.0
              </a>
              , diubah) dan aset CC0 dari Poly Haven. Foto dari Pexels: Roy Broo, Noval Gani, dan Tiger Lily. Toko dan
              orang di foto tidak terkait dengan RePasok.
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
