import { APP_CONFIG } from "@/lib/config";
import type { ApiErrorPayload } from "@/lib/types";

// Klien HTTP satu origin: cookie sesi HttpOnly, header X-CSRF-Token dan Idempotency-Key.

export class ApiClientError extends Error {
  constructor(
    /** 0 berarti tidak ada respons dari server (jaringan/timeout). */
    public readonly status: number,
    public readonly payload: ApiErrorPayload
  ) {
    super(payload.message);
    this.name = "ApiClientError";
  }

  /** Server mungkin sudah memproses permintaan, mungkin belum. */
  get outcomeUnknown(): boolean {
    return this.status < 400 || this.status >= 500;
  }
}

export function toApiError(error: unknown): ApiClientError {
  if (error instanceof ApiClientError) return error;
  return new ApiClientError(0, {
    code: "CLIENT_ERROR",
    message: error instanceof Error ? error.message : "Terjadi kesalahan di aplikasi.",
    trace_id: "",
  });
}

let csrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

// Server tanpa pekerja terus-menerus (mis. Vercel) menjalankan agen di dalam `POST /agent/run`,
// yang baru dijawab setelah analisis selesai. Server berpekerja langsung menjawab "worker".
let serverHasWorker = false;
let agentRequests = 0;
let lastAgentRequest = 0;
const AGENT_RETRY_MS = 10000;

/**
 * Minta server mengerjakan analisis yang menunggu. Hasilnya dipantau lewat status analisis,
 * jadi jawaban dan kegagalannya diabaikan, termasuk 401 (tidak mengalihkan ke halaman masuk).
 * `onlyIfIdle` untuk pemanggilan berulang saat memantau.
 */
export function wakeAgent({ onlyIfIdle = false } = {}): void {
  if (serverHasWorker || !csrfToken) return;
  if (onlyIfIdle && (agentRequests > 0 || Date.now() - lastAgentRequest < AGENT_RETRY_MS)) return;
  agentRequests += 1;
  lastAgentRequest = Date.now();
  fetch(`${APP_CONFIG.apiPrefix}/agent/run`, {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken },
    credentials: "same-origin",
    keepalive: true, // tetap terkirim walau halaman ditutup
  })
    .then(async (response) => {
      if (response.ok && (await response.json()).mode === "worker") serverHasWorker = true;
    })
    .catch(() => {})
    .finally(() => {
      agentRequests -= 1;
    });
}

// Kunci pengulangan per aksi yang hasilnya belum pasti. Aksi = metode + jalur + isi.
const pendingKeys = new Map<string, string>();

function newIdempotencyKey(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  // randomUUID hanya ada di konteks aman (HTTPS/localhost).
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

interface RequestOptions {
  method: "GET" | "POST" | "PATCH";
  body?: string;
  headers: Record<string, string>;
  signal?: AbortSignal;
  /** true: 401 dikembalikan sebagai kesalahan biasa (dipakai form login). */
  anonymous?: boolean;
}

async function send<T>(path: string, options: RequestOptions): Promise<T> {
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), APP_CONFIG.requestTimeoutMs);
  const abort = () => timeout.abort();
  options.signal?.addEventListener("abort", abort);

  let response: Response;
  let text: string;
  try {
    response = await fetch(`${APP_CONFIG.apiPrefix}${path}`, {
      method: options.method,
      headers: options.headers,
      body: options.body,
      credentials: "same-origin",
      cache: "no-store",
      signal: timeout.signal,
    });
    text = await response.text();
  } catch {
    throw new ApiClientError(0, {
      code: "NETWORK_ERROR",
      message: "Server tidak dapat dihubungi. Periksa koneksi lalu coba lagi.",
      trace_id: "",
    });
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", abort);
  }

  let data: unknown;
  let parsed = true;
  try {
    data = text ? JSON.parse(text) : undefined;
  } catch {
    parsed = false;
  }

  if (!response.ok) {
    if (response.status === 401 && !options.anonymous) {
      // Muat ulang penuh agar data sesi lama di memori ikut terbuang.
      window.location.assign(`/login?lanjut=${encodeURIComponent(window.location.pathname)}`);
    }
    const payload = data as Partial<ApiErrorPayload> | undefined;
    throw new ApiClientError(response.status, {
      code: payload?.code ?? `HTTP_${response.status}`,
      message: payload?.message ?? `Permintaan gagal (HTTP ${response.status}).`,
      trace_id: payload?.trace_id ?? "",
    });
  }

  if (!parsed) {
    throw new ApiClientError(response.status, {
      code: "BAD_RESPONSE",
      message: "Respons server tidak dapat dibaca.",
      trace_id: "",
    });
  }

  return data as T;
}

export function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  return send<T>(path, { method: "GET", headers: {}, signal });
}

/**
 * POST/PATCH. Mengulang aksi yang sama setelah hasil tidak pasti (jaringan/5xx)
 * memakai Idempotency-Key yang sama; setelah 2xx/4xx kuncinya dibuang.
 */
export async function apiMutate<T>(
  method: "POST" | "PATCH",
  path: string,
  body?: unknown,
  options: { anonymous?: boolean } = {}
): Promise<T> {
  const serialized = body === undefined ? undefined : JSON.stringify(body);
  const action = `${method} ${path} ${serialized ?? ""}`;
  const key = pendingKeys.get(action) ?? newIdempotencyKey();
  pendingKeys.set(action, key);

  const headers: Record<string, string> = { "Idempotency-Key": key };
  if (serialized !== undefined) headers["Content-Type"] = "application/json";
  if (csrfToken) headers["X-CSRF-Token"] = csrfToken;

  try {
    const result = await send<T>(path, {
      method,
      body: serialized,
      headers,
      anonymous: options.anonymous,
    });
    pendingKeys.delete(action);
    return result;
  } catch (error) {
    if (!toApiError(error).outcomeUnknown) pendingKeys.delete(action);
    throw error;
  } finally {
    // Perubahan data bisa mengantrekan analisis, juga saat ditolak karena usulan sudah basi.
    if (!options.anonymous && !path.startsWith("/auth/")) wakeAgent();
  }
}
