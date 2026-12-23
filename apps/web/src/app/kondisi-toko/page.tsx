import { AppShell } from "@/components/AppShell";

export default function KondisiTokoPage() {
  return (
    <AppShell title="Kondisi toko" screenLabel="Layar 1">
      <section className="card">
        <h2>Rencana Isi & Interaksi (Draf hlm. 2)</h2>
        <ul>
          <li>Input pemilik toko: stok tersedia, batas rak (kapasitas), kebutuhan harian, dan waktu pencatatan.</li>
          <li>Menampilkan tanggal penerimaan yang diterima dan status persetujuan (<code>opt_in</code>).</li>
          <li>Peringatan wajib apabila data berumur lebih dari 24 jam, kosong, atau salah satuan.</li>
          <li>Target endpoint: <code>POST /api/v1/stocks</code> dan <code>GET /api/v1/orders</code>.</li>
        </ul>
      </section>
    </AppShell>
  );
}
