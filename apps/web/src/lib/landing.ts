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
