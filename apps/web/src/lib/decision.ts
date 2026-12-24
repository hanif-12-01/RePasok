// Alur keputusan pada demo halaman publik: fungsi murni, tanpa API, model, atau penyimpanan.
// Aturannya meniru server: dua toko menyetujui untuk dirinya sendiri, perubahan data membatalkan
// usulan beserta persetujuannya, dan hanya distributor yang mengesahkan.
import { SCENARIOS } from "@/lib/landing";

export type Phase = "start" | "draft" | "pending" | "ready" | "committed" | "rejected" | "stale";
export type Approver = "A" | "partner";

export type Decision = {
  phase: Phase;
  /** true sesudah kebutuhan Toko B berubah dan A-C diusulkan. */
  replanned: boolean;
  approvedA: boolean;
  approvedPartner: boolean;
  /** Toko yang menolak, bila ada. */
  rejectedBy?: Approver;
};

export type Action =
  | { type: "find" }
  | { type: "publish" }
  | { type: "approve"; who: Approver }
  | { type: "reject"; who: Approver }
  | { type: "raiseDemand" }
  | { type: "replan" }
  | { type: "commit" }
  | { type: "reset" };

export const START: Decision = { phase: "start", replanned: false, approvedA: false, approvedPartner: false };

const approved = (state: Decision, who: Approver) => (who === "A" ? state.approvedA : state.approvedPartner);

/** Aksi yang tidak sah pada keadaan sekarang mengembalikan keadaan yang sama. */
export function decide(state: Decision, action: Action): Decision {
  const { phase } = state;
  switch (action.type) {
    case "find":
      return phase === "start" ? { ...state, phase: "draft" } : state;
    case "publish":
      return phase === "draft" ? { ...state, phase: "pending" } : state;
    case "approve": {
      if (phase !== "pending" || approved(state, action.who)) return state;
      const next = { ...state, [action.who === "A" ? "approvedA" : "approvedPartner"]: true };
      return { ...next, phase: next.approvedA && next.approvedPartner ? "ready" : "pending" };
    }
    case "reject":
      if (phase !== "pending" || approved(state, action.who)) return state;
      return { ...state, phase: "rejected", rejectedBy: action.who, approvedA: false, approvedPartner: false };
    case "raiseDemand":
      if (state.replanned || !state.approvedA || (phase !== "pending" && phase !== "ready")) return state;
      return { ...state, phase: "stale", approvedA: false, approvedPartner: false };
    case "replan":
      return phase === "stale" ? { ...START, phase: "draft", replanned: true } : state;
    case "commit":
      return phase === "ready" && state.approvedA && state.approvedPartner ? { ...state, phase: "committed" } : state;
    case "reset":
      return state === START ? state : START;
  }
}

export const can = (state: Decision, action: Action) => decide(state, action) !== state;

/** Kasus fixture yang sedang diusulkan. */
export const currentCase = (state: Decision) => (state.replanned ? SCENARIOS.cases.ac : SCENARIOS.cases.ab);

export type Days = Record<"A" | "B" | "C", number>;

/** Jadwal resmi di dalam simulasi. Berubah hanya sesudah disahkan. */
export function officialDays(state: Decision): Days {
  const { ab, ac } = SCENARIOS.cases;
  const days: Days = {
    A: ab.baseline.arrivalDay.a,
    B: ab.baseline.arrivalDay.partner,
    C: ac.baseline.arrivalDay.partner,
  };
  return state.phase === "committed" ? { ...days, ...swapDays(state) } : days;
}

/** Jadwal yang diusulkan untuk dua toko, atau null bila tidak ada usulan yang masih berlaku. */
export function proposedDays(state: Decision): Partial<Days> | null {
  return ["draft", "pending", "ready"].includes(state.phase) ? swapDays(state) : null;
}

function swapDays(state: Decision): Partial<Days> {
  const { partner, proposed } = currentCase(state);
  return { A: proposed.arrivalDay.a, [partner]: proposed.arrivalDay.partner };
}
