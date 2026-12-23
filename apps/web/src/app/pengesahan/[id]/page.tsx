import { AppShell } from "@/components/AppShell";

export default async function PengesahanDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  return (
    <AppShell title={`Pengesahan (${id})`} screenLabel="Layar 5">
      <section className="card">
        <h2>Rencana Isi & Interaksi (Draf hlm. 2 & 9)</h2>
        <ul>
          <li>Ringkasan persetujuan kedua toko, status data terakhir, dua alokasi, dan batas perubahan.</li>
          <li>Tombol aksi distributor: &ldquo;Sahkan pertukaran&rdquo; (terkunci selama permintaan berjalan).</li>
          <li>Jika koneksi gagal, periksa status menggunakan <code>Idempotency-Key</code> yang sama tanpa mengulangi perubahan.</li>
          <li>Target endpoint: <code>POST /api/v1/proposals/{id}/commit</code>.</li>
        </ul>
      </section>
    </AppShell>
  );
}
