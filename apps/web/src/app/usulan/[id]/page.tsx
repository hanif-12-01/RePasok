import { AppShell } from "@/components/AppShell";

export default async function UsulanDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  return (
    <AppShell title={`Tinjau usulan (${id})`} screenLabel="Layar 4">
      <section className="card">
        <h2>Rencana Isi & Interaksi (Draf hlm. 2)</h2>
        <ul>
          <li>Menampilkan tanggal awal dan tanggal baru, batas waktu jawab, biaya, dampak untuk toko sendiri, dan versi usulan.</li>
          <li>Prioritas layar ponsel: tanggal baru, dampak, batas waktu, dan dua tombol keputusan (Setuju / Tolak).</li>
          <li>Grafik stok milik toko sendiri sebagai rincian; jangan pernah menampilkan stok rinci toko lain.</li>
          <li>
            Jika data berubah (<code>STALE</code>), layar memuat ulang versi terkini dan menahan persetujuan lama.
          </li>
          <li>
            Target endpoint: <code>GET /api/v1/proposals/{id}</code>,{" "}
            <code>POST /api/v1/proposals/{id}/publish</code>,{" "}
            <code>POST /api/v1/proposals/{id}/decisions</code>.
          </li>
        </ul>
      </section>
    </AppShell>
  );
}
