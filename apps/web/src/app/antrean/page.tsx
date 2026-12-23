import { AppShell } from "@/components/AppShell";

export default function AntreanPage() {
  return (
    <AppShell title="Antrean pasokan" screenLabel="Layar 2">
      <section className="card">
        <h2>Rencana Isi & Interaksi (Draf hlm. 2)</h2>
        <ul>
          <li>Daftar pesanan distributor: kode produk (SKU), jumlah, tujuan, batas perubahan, dan status label.</li>
          <li>Distributor memilih pesanan berisiko untuk memicu analisis atau membuka pemeriksaan otomatis.</li>
          <li>Pesanan yang sudah terkunci wajib menampilkan penyebab pengunciannya.</li>
          <li>
            Target endpoint: <code>GET /api/v1/orders</code>, <code>POST /api/v1/slots</code>,{" "}
            <code>POST /api/v1/orders</code>, <code>PATCH /api/v1/orders/&#123;id&#125;</code>,{" "}
            <code>POST /api/v1/analyses</code>.
          </li>
        </ul>
      </section>
    </AppShell>
  );
}
