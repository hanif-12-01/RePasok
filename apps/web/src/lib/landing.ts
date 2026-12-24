// Data landing page. Angkanya berasal dari simulator (lihat tests/unit/test_landing_data.py).
import data from "@/lib/landing-scenarios.json";

export type CaseKey = keyof typeof data.cases;
export type ScenarioCase = (typeof data.cases)["ab"];

export const SCENARIOS = data;

export function totals(c: ScenarioCase, schedule: "baseline" | "proposed") {
  const onTime = c[schedule].scenarios[0];
  return {
    shortageA: onTime.shortageA,
    excessPartner: onTime.excessPartner,
    safeCount: c[schedule].scenarios.filter((s) => s.safe).length,
  };
}

export function lateLabel(lateA: number, latePartner: number, partner: string): string {
  if (lateA && latePartner) return "Keduanya terlambat 1 hari";
  if (lateA) return "A terlambat 1 hari";
  if (latePartner) return `${partner} terlambat 1 hari`;
  return "Tepat waktu";
}

const { storeA } = data;
const { ab } = data.cases;

export type ShopKey = "A" | "B";
export type Schedule = "awal" | "usulan";

/** Data harian Toko A dan B pada contoh A-B, bila kiriman tepat waktu. `closing` adalah stok akhir hari. */
export const SHOPS = {
  A: {
    ...storeA,
    arrival: { awal: ab.baseline.arrivalDay.a, usulan: ab.proposed.arrivalDay.a },
    closing: { awal: ab.baseline.closing.a, usulan: ab.proposed.closing.a },
  },
  B: {
    stock: ab.partnerStock,
    capacity: ab.partnerCapacity,
    demand: ab.partnerDemand,
    arrival: { awal: ab.baseline.arrivalDay.partner, usulan: ab.proposed.arrivalDay.partner },
    closing: { awal: ab.baseline.closing.partner, usulan: ab.proposed.closing.partner },
  },
} as const;

export const DAYS = [1, 2, 3, 4, 5, 6, 7];

/** Keadaan satu toko pada akhir hari tertentu. */
export function dayState(shop: ShopKey, schedule: Schedule, day: number) {
  const { capacity, closing, arrival } = SHOPS[shop];
  const units = closing[schedule][day - 1];
  const due = arrival[schedule];
  const over = Math.max(0, units - capacity);
  const note =
    over > 0
      ? `${over} unit di luar rak, menunggu di area penerimaan`
      : units === 0
        ? `Rak kosong. Kiriman tiba H${due}`
        : day === due
          ? `Kiriman ${data.qty} unit tiba hari ini`
          : day < due
            ? `Kiriman tiba H${due}`
            : `Kiriman sudah tiba H${due}`;
  return { units, capacity, over, empty: units === 0, risk: over > 0 || units === 0, note };
}
