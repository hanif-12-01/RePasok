import { AppShell } from "@/components/AppShell";

export default function RiwayatPage() {
  return (
    <AppShell title="Riwayat perubahan" screenLabel="Layar 6">
      <section className="card">
        <h2>Rencana Isi & Interaksi (Draf hlm. 2)</h2>
        <ul>
          <li>Catatan peristiwa berdasarkan waktu, pihak yang bertindak, dan identitas usulan.</li>
          <li>Menampilkan jadwal yang benar-benar tersimpan (terpisah dari prediksi simulasi).</li>
          <li>Toko hanya boleh melihat bagian miliknya; distributor dapat menelusuri alasan pembatalan.</li>
          <li>Target endpoint: <code>GET /api/v1/proposals/&#123;id&#125;/history</code>.</li>
        </ul>
      </section>
    </AppShell>
  );
}
