import { APP_CONFIG } from "@/lib/config";
import type { ApiErrorPayload } from "@/lib/types";

export class ApiClientError extends Error {
  constructor(
    public readonly status: number,
    public readonly payload: ApiErrorPayload
  ) {
    super(payload.message);
    this.name = "ApiClientError";
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH";
  body?: unknown;
  idempotencyKey?: string;
}

// Kerangka klien HTTP satu origin (cookie HttpOnly + header Idempotency-Key).
// TODO: Tambahkan header CSRF setelah skema sesi cookie ditetapkan tim.
export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = {};

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (method === "POST" || method === "PATCH") {
    if (!options.idempotencyKey) {
      throw new Error("Idempotency-Key wajib disertakan untuk mutasi POST/PATCH.");
    }
    headers["Idempotency-Key"] = options.idempotencyKey;
  }

  const response = await fetch(`${APP_CONFIG.apiPrefix}${path}`, {
    method,
    headers,
    credentials: "same-origin",
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    cache: "no-store",
  });

  if (!response.ok) {
    const payload = (await response.json()) as ApiErrorPayload;
    throw new ApiClientError(response.status, payload);
  }

  return (await response.json()) as T;
}
