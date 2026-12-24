import { AppShell } from "@/components/AppShell";
import { APP_CONFIG } from "@/lib/config";

export default async function AnalisisDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  return (
    <AppShell title={`Analisis agen (${id})`} screenLabel="Layar 3">
      <section className="card">
        <h2>Rencana Isi & Interaksi (Draf hlm. 2–3)</h2>
        <ul>
          <li>
            Polling status tugas melalui <code>GET /api/v1/analyses/{id}</code> setiap{" "}
            {APP_CONFIG.analysisPollIntervalMs / 1000} detik selama analisis berjalan.
          </li>
          <li>
            Menampilkan aktivitas alat tersaring, jumlah kandidat, perbandingan tanggal, dan kelas risiko (
            <code>PASS</code>/<code>FRAGILE</code>/<code>FAIL</code>).
          </li>
          <li>
            Menampilkan data yang kurang (<code>WAITING_INPUT</code>), tombol konfirmasi, serta aksi hentikan analisis (
            <code>POST /api/v1/analyses/{id}/cancel</code>).
          </li>
          <li>Jika tidak ada pasangan aman, tampilkan penyebab dan langkah tindak lanjut dengan jelas.</li>
        </ul>
      </section>
    </AppShell>
  );
}
