export const APP_CONFIG = {
  apiPrefix: process.env.NEXT_PUBLIC_API_PREFIX ?? "/api/v1",
  analysisPollIntervalMs: 2000, // Draf Teknis 0.1 hlm. 3: GET setiap 2 detik selama analisis berjalan.
  proposalPollIntervalMs: 5000, // menunggu keputusan pihak lain
  analysisGoal: "Cari jadwal aman",
  requestTimeoutMs: 20000,
  staleStockAfterMs: 24 * 60 * 60 * 1000, // Draf Teknis 0.1 hlm. 7
} as const;
