import { MobileMenu } from "./MobileMenu";
import styles from "./hero.module.css";

const NAV = [
  { href: "#masalah", label: "Tantangan" },
  { href: "#cara-kerja", label: "Cara kerja" },
  { href: "#coba", label: "Simulasi" },
  { href: "#teknologi", label: "Kendali AI" },
];

export function SiteHeader() {
  return (
    <header className={styles.header}>
      <div className={styles.bar}>
        <a href="#utama" className={styles.brand}>
          RePasok
        </a>
        <nav className={styles.nav} aria-label="Navigasi utama">
          {NAV.map((item) => (
            <a key={item.href} href={item.href}>
              {item.label}
            </a>
          ))}
        </nav>
        <MobileMenu items={NAV} />
        <a href="#coba" className={styles.cta}>
          Coba demo
        </a>
      </div>
    </header>
  );
}
