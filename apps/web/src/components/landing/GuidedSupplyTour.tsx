"use client";

import { useEffect, useRef, useState } from "react";

import { DAYS, SCENARIOS, SHOPS, lateLabel, totals } from "@/lib/landing";
import { Photo, type PhotoName } from "./Photo";
import { CheckIcon } from "./icons";
import styles from "./tour.module.css";
import { useMedia, useReducedMotion } from "./useMedia";

const { ab, ac } = SCENARIOS.cases;
const PAIRS = [ab, ac];
const EMPTY_DAY = SHOPS.A.closing.awal.indexOf(0) + 1; // hari pertama rak A habis
const DUE = SHOPS.A.arrival.awal;

type Chapter = { title: string; text: string; more: string; photo: PhotoName };

const CHAPTERS: Chapter[] = [
  {
    title: "Deteksi",
    text: `Stok Toko A habis pada akhir H${EMPTY_DAY}, sedangkan kirimannya baru tiba H${DUE}. RePasok menghitung ini sebelum rak kosong.`,
    more: `Dasarnya stok ${SHOPS.A.stock} unit, penjualan ${SHOPS.A.demand} unit per hari, dan jadwal kiriman yang sudah ada.`,
    photo: "cek-stok",
  },
  {
    title: "Cari alternatif",
    text: "Agen mencari pesanan lain yang setara: distributor, produk, dan jumlahnya sama, dan belum lewat batas perubahan jadwal.",
    more: "Pada contoh ini Toko B dan Toko C memenuhi syarat. Belum ada jadwal yang berubah.",
    photo: "gudang",
  },
  {
    title: "Uji rencana",
    text: `Setiap pasangan dihitung pada ${ab.proposed.scenarios.length} kemungkinan keterlambatan, bukan hanya saat semuanya tepat waktu.`,
    more: `B dan C sama-sama menutup kekurangan Toko A. B dipilih karena mencegah kelebihan ${totals(ab, "baseline").excessPartner} unit, sedangkan C ${totals(ac, "baseline").excessPartner} unit.`,
    photo: "daftar-periksa",
  },
  {
    title: "Ajukan",
    text: "Hasilnya disimpan sebagai draf. Toko A dan Toko B menyetujui untuk dirinya sendiri, lalu distributor yang mengesahkan.",
    more: "Sampai semuanya setuju, jadwal lama tetap berlaku.",
    photo: "tanda-tangan",
  },
];

/** Stok A turun hari demi hari pada bab pertama, lalu berhenti sehari sebelum kiriman tiba. */
function DetectDetail({ day }: { day: number }) {
  return (
    <div className={styles.countdown}>
      {DAYS.map((d) => (
        <span key={d} data-past={d <= day} data-due={d === DUE} data-empty={d <= day && SHOPS.A.closing.awal[d - 1] === 0}>
          <small>H{d}</small>
          <b>{d === DUE ? "Tiba" : d <= day ? SHOPS.A.closing.awal[d - 1] : "·"}</b>
        </span>
      ))}
      <p>Stok Toko A tiap akhir hari, dalam unit</p>
    </div>
  );
}

function CandidateDetail() {
  return (
    <ul className={styles.candidates}>
      {PAIRS.map((pair) => (
        <li key={pair.partner}>
          <strong>Toko {pair.partner}</strong>
          <span>
            {pair.partnerStock} dari {pair.partnerCapacity} unit · kiriman {SCENARIOS.qty} unit tiba H
            {pair.baseline.arrivalDay.partner}
          </span>
        </li>
      ))}
    </ul>
  );
}

function TestDetail() {
  return (
    <table className={styles.tests}>
      <thead>
        <tr>
          <th scope="col">Ditukar dengan</th>
          {ab.proposed.scenarios.map((s, i) => (
            <th key={i} scope="col">
              {lateLabel(s.lateA, s.latePartner, "Mitra")}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {PAIRS.map((pair) => (
          <tr key={pair.partner}>
            <th scope="row">Toko {pair.partner}</th>
            {pair.proposed.scenarios.map((s, i) => (
              <td key={i} data-label={lateLabel(s.lateA, s.latePartner, pair.partner)}>
                {s.safe && <CheckIcon />}
                {s.safe ? "Aman" : "Berisiko"}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function SubmitDetail() {
  return (
    <div className={styles.submit}>
      <ul>
        {["Toko A", "Toko B", "Distributor"].map((who) => (
          <li key={who}>
            <strong>{who}</strong>
            <span>Menunggu</span>
          </li>
        ))}
      </ul>
      <a href="#coba">Coba proses persetujuannya</a>
    </div>
  );
}

/** Satu panggung, empat bab. Layar lebar mengikuti guliran; layar kecil memakai tombol bab. */
export function GuidedSupplyTour() {
  const reduced = useReducedMotion();
  const pinned = useMedia("(min-width: 901px) and (min-height: 600px) and (prefers-reduced-motion: no-preference)");
  const [active, setActive] = useState(0);
  const [day, setDay] = useState(1);
  const list = useRef<HTMLOListElement>(null);

  // Bab yang melewati garis di sepertiga atas layar menjadi aktif. Guliran tetap milik pengguna.
  useEffect(() => {
    if (!pinned) return;
    const watch = new IntersectionObserver(
      (entries) => {
        for (const entry of entries)
          if (entry.isIntersecting) setActive(Number((entry.target as HTMLElement).dataset.chapter));
      },
      { rootMargin: "-38% 0px -60% 0px" },
    );
    for (const item of list.current!.children) watch.observe(item);
    return () => watch.disconnect();
  }, [pinned]);

  // Bab 1: stok turun mengikuti fixture sampai sehari sebelum kiriman tiba.
  useEffect(() => {
    if (active !== 0) return setDay(1);
    if (reduced) return setDay(DUE - 1);
    const timer = setInterval(() => setDay((d) => Math.min(d + 1, DUE - 1)), 650);
    return () => clearInterval(timer);
  }, [active, reduced]);

  function go(next: number) {
    if (pinned) list.current!.children[next].scrollIntoView({ behavior: "smooth", block: "start" });
    else setActive(next);
  }

  return (
    <div className={styles.tour} data-active={active}>
      <ol className={styles.chapters} ref={list}>
        {CHAPTERS.map((item, i) => (
          <li key={item.title} data-chapter={i} data-active={i === active}>
            <p className={styles.number}>{i + 1}</p>
            <h3>{item.title}</h3>
            <p>{item.text}</p>
            <p className={styles.more}>{item.more}</p>
          </li>
        ))}
      </ol>

      <div className={styles.sticky}>
        <div className={styles.photos}>
          {CHAPTERS.map((item, i) => (
            <Photo key={item.photo} name={item.photo} sizes="(max-width: 900px) 100vw, 850px" hidden={i !== active} />
          ))}
        </div>
        <div className={styles.detail} key={active}>
          {active === 0 && <DetectDetail day={day} />}
          {active === 1 && <CandidateDetail />}
          {active === 2 && <TestDetail />}
          {active === 3 && <SubmitDetail />}
        </div>
        <div className={styles.controls} role="group" aria-label="Bab tur" data-js>
          <button type="button" onClick={() => go(active - 1)} disabled={active === 0}>
            Sebelumnya
          </button>
          <div>
            {CHAPTERS.map((item, i) => (
              <button
                key={item.title}
                type="button"
                aria-label={`Bab ${i + 1}: ${item.title}`}
                aria-current={i === active ? "step" : undefined}
                onClick={() => go(i)}
              >
                {i + 1}
              </button>
            ))}
          </div>
          <button type="button" onClick={() => go(active + 1)} disabled={active === CHAPTERS.length - 1}>
            Berikutnya
          </button>
          <a href="#simulasi">Lewati tur</a>
        </div>
      </div>
    </div>
  );
}
