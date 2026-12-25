import { formatStore } from "@/lib/format";
import type { AnalysisPlan, AnalysisStatus, OrderStatus, ProposalState, Role } from "@/lib/types";

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  ALLOCATED: "Dialokasikan",
  PAID: "Sudah dibayar",
  LABELED: "Label sudah dibuat",
  LOADED: "Sudah dimuat",
};

/** Alasan pesanan tidak bisa ditukar lagi, atau null bila belum terkunci. */
export function lockReason(status: OrderStatus): string | null {
  if (status === "LABELED") return "Terkunci: label pengiriman sudah dibuat.";
  if (status === "LOADED") return "Terkunci: barang sudah dimuat.";
  return null;
}

export const ANALYSIS_STATUS_TEXT: Record<AnalysisStatus, { label: string; detail: string }> = {
  QUEUED: { label: "Menunggu antrean", detail: "Tugas belum diambil pekerja." },
  RUNNING: { label: "Sedang dianalisis", detail: "Agen sedang memeriksa kandidat." },
  WAITING_INPUT: {
    label: "Menunggu data",
    detail:
      "Toko perlu menyimpan stok terbaru di layar Kondisi toko. Setelah itu analisis baru dibuat otomatis. Jadwal tidak berubah.",
  },
  COMPLETED: { label: "Analisis selesai", detail: "Jadwal belum berubah." },
  CLOSED: {
    label: "Ditutup tanpa perubahan",
    detail: "Jadwal saat ini dipertahankan.",
  },
  INCOMPLETE: {
    label: "Tidak tuntas",
    detail: "Batas kerja analisis tercapai sebelum selesai. Jadwal tidak berubah.",
  },
  FAILED: {
    label: "Gagal",
    detail: "Analisis gagal. Jadwal tidak berubah.",
  },
  CANCELLED: { label: "Dibatalkan", detail: "Analisis dihentikan. Jadwal tidak berubah." },
};

export const SUPERSEDED_CODE = "SUPERSEDED_BY_NEW_DATA";

// Sumber kode: apps/api/app/{agent,services,domain}. Perbarui bila API menambah kode.
const REASON_TEXT: Record<string, string> = {
  // Alasan akhir tugas (agent/executor, agent/worker, agent/sql_store, services/data_changes)
  DRAFT_CREATED: "Draf usulan dibuat.",
  INPUT_REQUESTED: "Agen meminta data stok dari toko.",
  [SUPERSEDED_CODE]: "Data baru masuk, hasil tugas ini tidak dipakai.",
  BASELINE_ALREADY_SAFE: "Jadwal saat ini sudah aman, pertukaran tidak diperlukan.",
  NO_ELIGIBLE_CANDIDATE: "Tidak ada pesanan lain yang memenuhi syarat untuk ditukar.",
  NO_SAFE_CANDIDATE: "Tidak ada giliran pengganti yang aman.",
  INPUT_CHANGED:
    "Data pesanan berubah saat dianalisis. Mulai analisis lagi dari Antrean pasokan.",
  ORDER_NOT_FOUND: "Pesanan tidak ditemukan lagi.",
  TIME_LIMIT: "Batas waktu kerja analisis tercapai.",
  TOOL_LIMIT: "Batas jumlah panggilan alat tercapai.",
  CANDIDATE_LIMIT: "Batas jumlah kandidat tercapai sebelum ada hasil.",
  MODEL_NO_TOOL_CALL: "Model tidak memilih langkah berikutnya.",
  MODEL_UNAVAILABLE: "Layanan model tidak tersedia. Coba lagi nanti.",
  INTERNAL_ERROR: "Terjadi kesalahan di pekerja analisis.",
  RECOVERY_EXHAUSTED: "Tugas terputus dan batas pemulihan sudah habis.",
  // Data stok (agent/tools INPUT_REASON_CODES, domain/versioning)
  STOCK_MISSING: "Data stok belum diisi.",
  STOCK_DATA_STALE: "Data stok berumur lebih dari 24 jam.",
  MEASURED_AT_IN_FUTURE: "Waktu pencatatan stok berada di masa depan.",
  STOCK_UNIT_MISMATCH: "Satuan stok berbeda dengan satuan pesanan.",
  // Hasil panggilan alat (agent/executor)
  TOOL_NOT_ALLOWED: "Alat tidak diizinkan.",
  TOOL_NOT_ALLOWED_IN_STAGE: "Alat tidak boleh dipakai pada tahap ini.",
  INVALID_ARGUMENTS: "Argumen alat tidak sah.",
  OUT_OF_SCOPE: "Permintaan di luar lingkup tugas.",
  ANCHOR_DATA_UNUSABLE: "Data pesanan utama belum bisa dipakai.",
  STALE_VERSION: "Data berubah, hasil lama dibuang dan diuji ulang.",
  UNKNOWN_CANDIDATE_REF: "Kandidat tidak dikenal.",
  ALREADY_SIMULATED: "Kandidat sudah disimulasikan.",
  CANDIDATE_NOT_ELIGIBLE: "Kandidat tidak lagi memenuhi syarat.",
  UNKNOWN_RUN_REF: "Hasil simulasi tidak dikenal.",
  NOT_TOP_RANKED: "Bukan kandidat peringkat teratas.",
  CLOSE_REASON_MISMATCH: "Alasan penutupan tidak sesuai data.",
  INPUT_REQUEST_MISMATCH: "Permintaan data tidak sesuai kebutuhan.",
  // Penyaringan pasangan (domain/eligibility, agent/executor)
  SAME_ORDER: "Pesanan yang sama.",
  SAME_STORE: "Kedua pesanan milik toko yang sama.",
  INVALID_QTY: "Jumlah pesanan tidak sah.",
  DISTRIBUTOR_MISMATCH: "Distributor berbeda.",
  SKU_MISMATCH: "Produk berbeda.",
  UNIT_MISMATCH: "Satuan pesanan berbeda.",
  QTY_MISMATCH: "Jumlah pesanan berbeda.",
  SERVICE_MISMATCH: "Layanan kirim berbeda.",
  COST_MISMATCH: "Biaya kirim berbeda.",
  ROUTE_MISMATCH: "Rute berbeda.",
  SAME_ETA_DATE: "Tanggal tiba sama.",
  OUT_OF_HORIZON: "Tanggal di luar rentang tujuh hari.",
  OUTSIDE_STORE_A_WINDOW: "Di luar rentang penerimaan toko pertama.",
  OUTSIDE_STORE_B_WINDOW: "Di luar rentang penerimaan toko kedua.",
  ORDER_ON_HOLD: "Pesanan sedang ditahan usulan lain.",
  PREVIOUSLY_REJECTED: "Pasangan ini pernah ditolak.",
  MULTIPLE_DELIVERIES_FOR_STORE_SKU: "Toko punya lebih dari satu kiriman untuk produk ini.",
  // Hasil simulasi (domain/simulation)
  SAFE_IMPROVEMENT: "Ditemukan pertukaran yang mengurangi risiko dan tetap aman bila terlambat.",
  NO_BASELINE_RISK: "Jadwal saat ini sudah aman, pertukaran tidak diperlukan.",
  SHORTAGE_ON_NORMAL: "Jadwal pengganti membuat stok kurang.",
  EXCESS_ON_NORMAL: "Jadwal pengganti melebihi kapasitas toko.",
  SHORTAGE_AND_EXCESS_ON_NORMAL: "Jadwal pengganti membuat stok kurang dan melebihi kapasitas.",
  SHORTAGE_IF_LATE: "Stok bisa kurang bila kiriman terlambat satu hari.",
  EXCESS_IF_LATE: "Kapasitas bisa terlampaui bila kiriman terlambat satu hari.",
  SHORTAGE_AND_EXCESS_IF_LATE: "Stok dan kapasitas bermasalah bila kiriman terlambat satu hari.",
  PAID_ORDER_NEEDS_POLICY: "Pesanan yang sudah dibayar belum boleh ditukar.",
  ORDER_LOCKED_OR_LABELED: "Pesanan sudah terkunci atau berlabel.",
  STORE_NOT_OPTED_IN: "Toko belum bersedia jadwalnya ditukar.",
  CUTOFF_PASSED: "Batas waktu perubahan sudah lewat.",
};

const STAGE_LABELS: Record<string, string> = {
  PLAN: "Menyusun rencana",
  START: "Awal",
  NEEDS_INPUT: "Perlu data",
  CASE_READ: "Kasus sudah dibaca",
  CANDIDATES: "Memeriksa kandidat",
  SIMULATING: "Simulasi",
  RANKED: "Sudah diperingkat",
  DONE: "Selesai",
};

export function stageLabel(stage: string): string {
  return STAGE_LABELS[stage] ?? stage;
}

/** Kode yang belum dikenal ditampilkan apa adanya. */
export function reasonText(code: string): string {
  return REASON_TEXT[code] ?? code;
}

const TOOL_LABELS: Record<string, string> = {
  plan_task: "Menyusun rencana",
  read_case: "Membaca kasus",
  request_input: "Meminta data",
  find_candidates: "Mencari kandidat",
  simulate_pair: "Simulasi pasangan",
  rank_candidates: "Memeringkat kandidat",
  create_draft: "Membuat draf usulan",
  close_case: "Menutup kasus",
};

export function toolLabel(tool: string): string {
  return TOOL_LABELS[tool] ?? tool;
}

const NOT_ALLOWED_TEXT: Record<string, string> = {
  APPROVE_OR_COMMIT:
    "Menyetujui atau menerapkan usulan tidak bisa dilakukan agen. Keputusan tetap di toko dan distributor.",
  SEND_MESSAGE: "Mengirim pesan tidak bisa dilakukan agen.",
  PAYMENT: "Pembayaran tidak bisa dilakukan agen.",
  UNSUPPORTED: "Ada bagian instruksi yang belum bisa diikuti agen, jadi diabaikan.",
};

export function notAllowedText(code: string): string {
  return NOT_ALLOWED_TEXT[code] ?? NOT_ALLOWED_TEXT.UNSUPPORTED;
}

/** Kalimat dan langkah disusun aplikasi dari batasan terstruktur, bukan dari teks model. */
export function describePlan(plan: AnalysisPlan, orderId: string) {
  const names = (ids: string[]) => ids.map(formatStore).join(", ");
  const excluded = plan.excluded_store_ids.length ? names(plan.excluded_store_ids) : null;
  const only = plan.only_requested ? names(plan.only_store_ids) : null;

  let summary = `Mencari jadwal aman untuk pesanan ${orderId}`;
  if (only) summary += ` hanya bersama ${only}`;
  if (excluded) summary += ` tanpa melibatkan ${excluded}`;
  if (only === "") summary += ", tetapi toko yang Anda sebut tidak punya pesanan aktif";

  let search = "Mencari calon pasangan";
  if (only) search += ` di antara ${only}`;
  else if (excluded) search += ` selain ${excluded}`;

  return {
    summary: `${summary}.`,
    steps: [
      `Membaca kondisi pesanan ${orderId}`,
      search,
      "Menghitung setiap calon",
      "Membuat draf untuk yang terbaik, bila ada yang aman",
    ],
  };
}

export type Tone = "neutral" | "wait" | "ok" | "bad";

export const PROPOSAL_STATE_TEXT: Record<
  ProposalState,
  { label: string; tone: Tone; detail: Record<Role, string> }
> = {
  DRAFT: {
    label: "Draf",
    tone: "neutral",
    detail: { DISTRIBUTOR: "Belum dikirim ke toko. Jadwal belum berubah.", STORE: "" },
  },
  PENDING: {
    label: "Menunggu keputusan toko",
    tone: "wait",
    detail: {
      DISTRIBUTOR: "Kedua toko harus setuju sebelum Anda bisa mengesahkan. Jadwal belum berubah.",
      STORE: "Ini masih usulan. Jadwal resmi belum berubah.",
    },
  },
  READY: {
    label: "Siap disahkan",
    tone: "wait",
    detail: {
      DISTRIBUTOR: "Kedua toko sudah setuju. Jadwal baru berlaku setelah Anda mengesahkan.",
      STORE: "Kedua toko sudah setuju. Jadwal resmi berubah setelah distributor mengesahkan.",
    },
  },
  COMMITTED: {
    label: "Sudah disahkan",
    tone: "ok",
    detail: {
      DISTRIBUTOR: "Kedua jadwal sudah ditukar.",
      STORE: "Jadwal baru sudah resmi.",
    },
  },
  REJECTED: {
    label: "Ditolak",
    tone: "bad",
    detail: {
      DISTRIBUTOR: "Salah satu toko menolak. Jadwal awal tetap berlaku.",
      STORE: "Usulan ini ditolak. Jadwal awal tetap berlaku.",
    },
  },
  EXPIRED: {
    label: "Lewat batas waktu",
    tone: "bad",
    detail: {
      DISTRIBUTOR: "Tidak semua pihak menjawab tepat waktu. Jadwal awal tetap berlaku.",
      STORE: "Batas jawab sudah lewat. Jadwal awal tetap berlaku.",
    },
  },
  STALE: {
    label: "Tidak berlaku lagi",
    tone: "bad",
    detail: {
      DISTRIBUTOR: "Data berubah setelah usulan dibuat. Jadwal awal tetap berlaku.",
      STORE: "Data berubah setelah usulan dibuat. Jadwal awal tetap berlaku.",
    },
  },
};

const HISTORY_ACTION: Record<string, string> = {
  PROPOSAL_PUBLISHED: "Usulan dikirim ke kedua toko",
  PROPOSAL_COMMITTED: "Pertukaran disahkan",
  PROPOSAL_REJECTED: "Usulan berhenti karena ditolak",
  PROPOSAL_EXPIRED: "Batas waktu usulan lewat",
  PROPOSAL_STALE: "Usulan tidak berlaku karena data berubah",
};

export function historyText(event: { action: string; choice: string | null }): string {
  if (event.action === "STORE_DECISION") {
    return event.choice === "APPROVE" ? "Toko setuju" : "Toko menolak";
  }
  return HISTORY_ACTION[event.action] ?? event.action;
}

export const ROLE_LABELS: Record<Role | "SYSTEM", string> = {
  DISTRIBUTOR: "Distributor",
  STORE: "Toko",
  SYSTEM: "Sistem",
};
