"use client";

import { useEffect, useState } from "react";

import { Logo } from "@/components/Logo";

import { MobileMenu } from "./MobileMenu";
import styles from "./hero.module.css";

export const NAV = [
  { href: "#masalah", label: "Tantangan" },
  { href: "#cara-kerja", label: "Cara kerja" },
  { href: "#simulasi", label: "Simulasi" },
  { href: "/login", label: "Masuk" },
];

/** Header menempel; warnanya mengikuti bagian di bawahnya dan tautan bagian aktif ditandai. */
export function SiteHeader() {
  const [here, setHere] = useState<{ id: string; surface: string }>({ id: "", surface: "dark" });

  useEffect(() => {
    // jalur tipis tepat di bawah header: hanya satu bagian yang bisa menyentuhnya
    const watch = new IntersectionObserver(
      (entries) => {
        for (const { isIntersecting, target } of entries)
          if (isIntersecting) setHere({ id: target.id, surface: (target as HTMLElement).dataset.surface ?? "light" });
      },
      { rootMargin: "-90px 0px -85% 0px" },
    );
    for (const section of document.querySelectorAll("[data-surface]")) {
      if (section.tagName !== "HEADER") watch.observe(section);
    }
    return () => watch.disconnect();
  }, []);

  return (
    <header className={styles.header} data-tone={here.surface}>
      <div className={styles.bar}>
        <a href="#utama" className={styles.brand}>
          <Logo on="auto" />
        </a>
        <nav className={styles.nav} aria-label="Navigasi utama">
          {NAV.map((item) => (
            <a key={item.href} href={item.href} aria-current={item.href === `#${here.id}` ? "location" : undefined}>
              {item.label}
            </a>
          ))}
        </nav>
        <MobileMenu items={NAV} current={here.id} />
        <a href="#coba" className={styles.cta} aria-current={here.id === "coba" ? "location" : undefined}>
          Coba demo
        </a>
      </div>
    </header>
  );
}
