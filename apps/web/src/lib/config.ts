export const APP_CONFIG = {
  apiPrefix: process.env.NEXT_PUBLIC_API_PREFIX ?? "/api/v1",
  analysisPollIntervalMs: 2000, // Draf Teknis 0.1 hlm. 3: GET setiap 2 detik selama analisis berjalan.
} as const;
