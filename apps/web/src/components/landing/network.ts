// Data panggung hero. Semua angka berasal dari fixture simulator. Tanpa impor three.js.
import { SCENARIOS, totals } from "@/lib/landing";

export type NodeId = "warehouse" | "A" | "B" | "C";
export type Mode = "awal" | "usulan";
export type Variant = "desktop" | "mobile";
export type SceneStatus = "loading" | "ready" | "failed";
export type SceneHandle = {
  rotate: (degrees: number) => void;
  zoom: (step: number) => void;
  reset: () => void;
};

// Sama dengan kamera poster di assets-src/blender/network.py (target dalam sumbu three.js).
export const VIEWS = {
  desktop: { az: 20, el: 28, width: 25.6, target: [-0.55, 1.2, -3.2] },
  mobile: { az: 15, el: 31, width: 24.64, target: [-0.73, 1.1, -3.2] },
} as const;

/** Toko yang jadwalnya ditukar pada usulan; garis informasi mengarah ke keduanya. */
export const SWAPPED: NodeId[] = ["A", "B"];

type NetworkNode = { label: string; group: string; anchor: string; pad: [number, number]; risk: boolean };

export const NODES: Record<NodeId, NetworkNode> = {
  warehouse: { label: "Gudang", group: "WAREHOUSE", anchor: "ANCHOR_WAREHOUSE", pad: [10.2, 6], risk: false },
  A: { label: "Toko A", group: "SHOP_A", anchor: "ANCHOR_SHOP_A", pad: [5.6, 4], risk: true },
  B: { label: "Toko B", group: "SHOP_B", anchor: "ANCHOR_SHOP_B", pad: [5.6, 4], risk: false },
  C: { label: "Toko C", group: "SHOP_C", anchor: "ANCHOR_SHOP_C", pad: [5.6, 4], risk: false },
};

export const NODE_IDS = Object.keys(NODES) as NodeId[];

const { storeA, cases, qty } = SCENARIOS;
const { ab, ac } = cases;
const before = totals(ab, "baseline");
const after = totals(ab, "proposed");

/** Hari tiba yang ditampilkan di label; `was` terisi hanya bila usulan memindahkannya. */
export function arrival(id: NodeId, mode: Mode): { day: number; was?: number } | null {
  if (id === "warehouse") return null;
  if (id === "C") return { day: ac.baseline.arrivalDay.partner };
  const key = id === "A" ? "a" : "partner";
  const day = ab.baseline.arrivalDay[key];
  return mode === "awal" ? { day } : { day: ab.proposed.arrivalDay[key], was: day };
}

export type NodeInfo = { badge: string; tone: "risk" | "safe" | "pending"; lines: string[] };

const shop = (stock: number, capacity: number, demand: number) =>
  `${stock} dari ${capacity} unit · terjual ${demand} per hari`;

export function describe(id: NodeId, mode: Mode): NodeInfo {
  const next = mode === "usulan";
  const pending = { badge: "Usulan · belum disetujui", tone: "pending" as const };
  const days = arrival(id, mode);
  const moved = days?.was ? `Kiriman H${days.was} → H${days.day}` : `Kiriman tiba H${days?.day}`;

  if (id === "warehouse")
    return next
      ? { ...pending, lines: ["Giliran Toko A dan B ditukar", `Jumlah kiriman tetap ${qty} unit`] }
      : { badge: "Distributor", tone: "safe", lines: ["Memasok Toko A, B, dan C", `${qty} unit per giliran kirim`] };
  if (id === "A")
    return {
      ...(next ? pending : { badge: "Stok menipis", tone: "risk" as const }),
      lines: [
        shop(storeA.stock, storeA.capacity, storeA.demand),
        moved,
        next
          ? `Permintaan tak terpenuhi ${before.shortageA} → ${after.shortageA} unit (simulasi)`
          : `${before.shortageA} unit permintaan tak terpenuhi dalam 7 hari`,
      ],
    };
  if (id === "B")
    return {
      ...(next ? pending : { badge: "Stok cukup", tone: "safe" as const }),
      lines: [
        shop(ab.partnerStock, ab.partnerCapacity, ab.partnerDemand),
        moved,
        next
          ? `Kelebihan rak ${before.excessPartner} → ${after.excessPartner} unit (simulasi)`
          : `Kiriman melebihi rak ${before.excessPartner} unit`,
      ],
    };
  return {
    badge: next ? "Tidak ikut ditukar" : "Stok cukup",
    tone: "safe",
    lines: [shop(ac.partnerStock, ac.partnerCapacity, ac.partnerDemand), moved],
  };
}
