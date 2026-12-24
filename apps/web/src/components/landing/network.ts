// Data panggung 3D yang dipakai hero, tantangan, tur, dan demo. Semua angka berasal dari fixture simulator. Tanpa impor three.js.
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
/** Arah kamera: titik yang disorot, seberapa jauh kamera pindah ke sana (0 sampai 1), zoom, dan putaran. */
export type Pose = { at: NodeId | null; blend: number; zoom: number; turn?: number };
/** Hari tiba pada label; `was` terisi bila jadwal yang tampil berbeda dari jadwal awal. */
export type Chip = { day: number; was?: number };
export type Chips = Partial<Record<NodeId, Chip>>;
export type Stock = Partial<Record<NodeId, { units: number; capacity: number }>>;
/** Kendaraan hanya berangkat sesudah pertukaran disahkan dalam simulasi. */
export type Trip = "dock" | "go" | "arrived";

export const HOME: Pose = { at: null, blend: 0, zoom: 1 };

// Sama dengan kamera poster di assets-src/blender/network.py (target dalam sumbu three.js).
export const VIEWS = {
  desktop: { az: 20, el: 28, width: 25.6, target: [-0.55, 1.2, -3.2] },
  mobile: { az: 15, el: 31, width: 24.64, target: [-0.73, 1.1, -3.2] },
} as const;

/** Toko yang jadwalnya ditukar pada usulan; garis informasi mengarah ke keduanya. */
export const SWAPPED: NodeId[] = ["A", "B"];

/** Jalur kendaraan dari dok ke depan Toko A, sumbu (x, z) three.js; belokan memakai titik kendali. */
export const VAN_ROUTE = [
  { to: [-7.3, -6.3] },
  { to: [-8.8, -4.8], via: [-8.8, -6.3] },
  { to: [-8.8, 2.05] },
  { to: [-7.3, 3.55], via: [-8.8, 3.55] },
  { to: [-4.9, 3.55] },
] as { to: [number, number]; via?: [number, number] }[];
export const VAN_START: [number, number] = [-2.9, -6.3];

const HALF_FILM = 18 / 135; // sensor 36 mm, lensa 135 mm: sama dengan kamera poster

/** Proyeksi titik dunia ke pecahan bingkai poster, untuk jalur kendaraan pada tampilan ringan. */
export function project(variant: Variant, aspect: number, [x, y, z]: [number, number, number]) {
  const view = VIEWS[variant];
  const az = (view.az * Math.PI) / 180;
  const el = (view.el * Math.PI) / 180;
  const [dx, dy, dz] = [x - view.target[0], y - view.target[1], z - view.target[2]];
  const right = dx * Math.cos(az) - dz * Math.sin(az);
  const back = dx * Math.sin(az) + dz * Math.cos(az);
  const up = dy * Math.cos(el) - back * Math.sin(el);
  const depth = view.width / (2 * HALF_FILM) - (dy * Math.sin(el) + back * Math.cos(el));
  return { x: 0.5 + right / depth / HALF_FILM / 2, y: 0.5 - ((up / depth / HALF_FILM) * aspect) / 2 };
}

/** Jumlah kardus yang digambar untuk sejumlah unit; kelebihan kapasitas ditaruh di area penerimaan. */
export function cartons(units: number, capacity: number, shelf: number, total: number): number {
  const scaled = Math.round((units / capacity) * shelf);
  if (units <= capacity) return scaled;
  return Math.min(total, Math.max(shelf + 1, scaled));
}

type NetworkNode = {
  label: string;
  group: string;
  anchor: string;
  centre: [number, number, number];
  pad: [number, number];
  risk: boolean;
};

export const NODES: Record<NodeId, NetworkNode> = {
  warehouse: { label: "Gudang", group: "WAREHOUSE", anchor: "ANCHOR_WAREHOUSE", centre: [0.6, 2.4, -9.8], pad: [10.2, 6], risk: false },
  A: { label: "Toko A", group: "SHOP_A", anchor: "ANCHOR_SHOP_A", centre: [-5.2, 1.675, 0], pad: [5.6, 4], risk: true },
  B: { label: "Toko B", group: "SHOP_B", anchor: "ANCHOR_SHOP_B", centre: [0, 1.675, 0.3], pad: [5.6, 4], risk: false },
  C: { label: "Toko C", group: "SHOP_C", anchor: "ANCHOR_SHOP_C", centre: [5.3, 1.675, 0], pad: [5.6, 4], risk: false },
};

export const NODE_IDS = Object.keys(NODES) as NodeId[];

const { storeA, cases, qty } = SCENARIOS;
const { ab, ac } = cases;
const before = totals(ab, "baseline");
const after = totals(ab, "proposed");

/** Hari tiba yang ditampilkan di label; `was` terisi hanya bila usulan memindahkannya. */
export function arrival(id: NodeId, mode: Mode): Chip | null {
  if (id === "warehouse") return null;
  if (id === "C") return { day: ac.baseline.arrivalDay.partner };
  const key = id === "A" ? "a" : "partner";
  const day = ab.baseline.arrivalDay[key];
  return mode === "awal" ? { day } : { day: ab.proposed.arrivalDay[key], was: day };
}

export function arrivals(mode: Mode): Chips {
  return Object.fromEntries(NODE_IDS.map((id) => [id, arrival(id, mode)]).filter(([, chip]) => chip));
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
