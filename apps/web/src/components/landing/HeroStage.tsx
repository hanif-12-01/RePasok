import type { CSSProperties } from "react";
import anchors from "../../../public/landing/anchors.json";
import styles from "@/app/landing.module.css";
import { SCENARIOS } from "@/lib/landing";

// Posisi dari Blender (pecahan bingkai) diteruskan sebagai variabel CSS; tata letak sempit mengabaikannya.
const at = (p: { x: number; y: number }, minY = 0) =>
  ({ "--x": `${p.x * 100}%`, "--y": `${Math.max(p.y, minY) * 100}%` }) as CSSProperties;

const PINS = [
  { key: "warehouse", label: "Gudang distributor", amber: false },
  { key: "roofC", label: "Toko C", amber: false },
  { key: "roofA", label: "Toko A", amber: true },
  { key: "roofB", label: "Toko B", amber: false },
] as const;

const DAYS = [1, 2, 3, 4, 5, 6, 7];

interface CardProps {
  name: string;
  badge: string;
  amber?: boolean;
  fact: string;
  risk: string;
  from: number;
  to: number;
  style: CSSProperties;
}

function HeroCard({ name, badge, amber, fact, risk, from, to, style }: CardProps) {
  return (
    <article className={amber ? `${styles.heroCard} ${styles.amber}` : styles.heroCard} style={style}>
      <p className={styles.heroCardHead}>
        <b>{name}</b>
        <em>{badge}</em>
      </p>
      <p>{fact}</p>
      <p className={styles.heroRisk}>{risk}</p>
      <div className={styles.heroWeek} aria-hidden="true">
        {DAYS.map((d) => (
          <span key={d} className={d === to ? styles.heroNew : d === from ? styles.heroOld : undefined}>
            H{d}
          </span>
        ))}
      </div>
      <p className={styles.heroMove}>
        Tiba{" "}
        <span aria-hidden="true">
          <s>H{from}</s> → <strong>H{to}</strong>
        </span>
        <span className={styles.srOnly}>
          hari ke-{from}, diusulkan pindah ke hari ke-{to}
        </span>
      </p>
    </article>
  );
}

/** Adegan hero: render 3D dengan label dan dua kartu jadwal. Angkanya dari simulator. */
export function HeroStage() {
  const { ab } = SCENARIOS.cases;
  const { storeA } = SCENARIOS;
  const now = ab.baseline.arrivalDay;
  const next = ab.proposed.arrivalDay;

  return (
    <div className={styles.heroStage}>
      <div className={styles.heroScene}>
        <picture>
          <source media="(min-width: 1101px)" srcSet="/landing/hero-desktop.webp" width={2160} height={1350} />
          <img
            src="/landing/hero-mobile.webp"
            alt="Ilustrasi 3D jaringan pasokan: rak Toko A hampir kosong, rak Toko B penuh, serta Toko C, gudang distributor, dan mobil pengantar."
            width={972}
            height={1215}
            fetchPriority="high"
          />
        </picture>
        {(["desktop", "mobile"] as const).map((size) => (
          <ul key={size} className={size === "desktop" ? styles.pinsDesktop : styles.pinsMobile} aria-hidden="true">
            {PINS.map((pin) => (
              <li key={pin.key} className={pin.amber ? styles.amber : undefined} style={at(anchors[size][pin.key], 0.1)}>
                {pin.label}
              </li>
            ))}
          </ul>
        ))}
      </div>

      <div className={styles.heroCards}>
        <HeroCard
          name="Toko A"
          badge="Stok menipis"
          amber
          fact={`Sisa ${storeA.stock} unit · terjual ${storeA.demand} per hari`}
          risk={`Kurang ${ab.baseline.scenarios[0].shortageA} unit sebelum barang tiba`}
          from={now.a}
          to={next.a}
          style={at(anchors.desktop.cardA)}
        />
        <HeroCard
          name="Toko B"
          badge="Rak hampir penuh"
          fact={`${ab.partnerStock} dari ${ab.partnerCapacity} unit · terjual ${ab.partnerDemand} per hari`}
          risk={`Kiriman H${now.partner} melebihi rak ${ab.baseline.scenarios[0].excessPartner} unit`}
          from={now.partner}
          to={next.partner}
          style={at(anchors.desktop.cardB)}
        />
        <p className={styles.swap} style={at(anchors.desktop.swap)}>
          <i aria-hidden="true">⇄</i>
          <b>Usulan tukar giliran</b>
        </p>
      </div>
    </div>
  );
}
