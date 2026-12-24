// Data panggung 3D yang dipakai hero dan adegannya. Tanpa impor three.js.
import { SCENARIOS } from "@/lib/landing";

export type NodeId = "warehouse" | "A" | "B" | "C";
export type Variant = "desktop" | "mobile";
export type SceneStatus = "loading" | "ready" | "failed";
export type SceneHandle = { rotate: (degrees: number) => void; reset: () => void };

// Sama dengan kamera poster di assets-src/blender/network.py (target dalam sumbu three.js).
export const VIEWS = {
  desktop: { az: 20, el: 28, width: 25.6, target: [-0.55, 1.2, -3.2] },
  mobile: { az: 15, el: 31, width: 24.64, target: [-0.73, 1.1, -3.2] },
} as const;

const { storeA, cases, qty } = SCENARIOS;
const day = cases.ab.baseline.arrivalDay;

export type NetworkNode = {
  label: string;
  group: string;
  anchor: string;
  pad: [number, number];
  tone: number;
  status: "risk" | "safe";
  badge: string;
  lines: [string, string];
};

const shop = (stock: number, capacity: number, demand: number) =>
  `${stock} dari ${capacity} unit · terjual ${demand} per hari`;

export const NODES: Record<NodeId, NetworkNode> = {
  warehouse: {
    label: "Gudang",
    group: "WAREHOUSE",
    anchor: "ANCHOR_WAREHOUSE",
    pad: [10.2, 6],
    tone: 0xb8ed90,
    status: "safe",
    badge: "Distributor",
    lines: ["Memasok Toko A, B, dan C", `${qty} unit per giliran kirim`],
  },
  A: {
    label: "Toko A",
    group: "SHOP_A",
    anchor: "ANCHOR_SHOP_A",
    pad: [5.6, 4],
    tone: 0xf5ba70,
    status: "risk",
    badge: "Stok menipis",
    lines: [shop(storeA.stock, storeA.capacity, storeA.demand), `Kiriman tiba H${day.a}`],
  },
  B: {
    label: "Toko B",
    group: "SHOP_B",
    anchor: "ANCHOR_SHOP_B",
    pad: [5.6, 4],
    tone: 0xb8ed90,
    status: "safe",
    badge: "Stok cukup",
    lines: [shop(cases.ab.partnerStock, cases.ab.partnerCapacity, cases.ab.partnerDemand), `Kiriman tiba H${day.partner}`],
  },
  C: {
    label: "Toko C",
    group: "SHOP_C",
    anchor: "ANCHOR_SHOP_C",
    pad: [5.6, 4],
    tone: 0xb8ed90,
    status: "safe",
    badge: "Stok cukup",
    lines: [
      shop(cases.ac.partnerStock, cases.ac.partnerCapacity, cases.ac.partnerDemand),
      `Kiriman tiba H${cases.ac.baseline.arrivalDay.partner}`,
    ],
  },
};

export const NODE_IDS = Object.keys(NODES) as NodeId[];
