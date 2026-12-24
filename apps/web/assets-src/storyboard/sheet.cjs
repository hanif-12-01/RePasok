/* Lembar storyboard (bukan halaman produksi): node sheet.cjs
 * Menumpuk overlay HTML di atas frame Blender, lalu memotretnya dengan Edge terpasang.
 * Angka diambil dari data simulator, bukan diketik ulang. */
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { chromium } = require("@playwright/test");

const dir = __dirname;
const read = (p) => JSON.parse(fs.readFileSync(path.join(dir, p), "utf8"));
const data = read("../../src/lib/landing-scenarios.json");
const ab = data.cases.ab;
const A = data.storeA;
const base = ab.baseline.scenarios[0];
const after = ab.proposed.scenarios[0];
const now = ab.baseline.arrivalDay;
const next = ab.proposed.arrivalDay;
const safe = ab.proposed.scenarios.filter((s) => s.safe).length;
const total = ab.proposed.scenarios.length;

const pts = (name) => read(`${name}.points.json`);
const hero = read("../hero-v2/desktop.anchors.json");

const at = (p, dx = 0, dy = 0, minY = 0.07) =>
  `left:${((p.x + dx) * 100).toFixed(2)}%;top:${(Math.max(p.y + dy, minY) * 100).toFixed(2)}%`;
const pin = (p, label, amber) => `<span class="pin${amber ? " amber" : ""}" style="${at(p)}">${label}</span>`;
const week = (on, old) =>
  `<div class="week">${[1, 2, 3, 4, 5, 6, 7]
    .map((d) => `<span class="${d === on ? "new" : d === old ? "old" : ""}">H${d}</span>`)
    .join("")}</div>`;

const card = ({ name, badge, amber, lines, on, old, move, style }) => `
  <div class="card" style="${style}">
    <header><b>${name}</b><em class="${amber ? "amber" : ""}">${badge}</em></header>
    ${lines.map((l) => `<p>${l}</p>`).join("")}
    ${week(on, old)}
    <p class="move">${move}</p>
  </div>`;

/* garis data jadwal: dari gudang ke toko, bukan jalur barang antar toko */
const links = (list) => `
  <svg class="links" viewBox="0 0 100 62.5" preserveAspectRatio="none">
    ${list
      .map(([a, b]) => {
        const x1 = a.x * 100, y1 = Math.max(a.y, 0.07) * 62.5, x2 = b.x * 100, y2 = b.y * 62.5;
        const d = `M${x1} ${y1} Q ${(x1 + x2) / 2} ${(y1 + y2) / 2 - 7} ${x2} ${y2}`;
        return `<path d="${d}"/><circle cx="${x1}" cy="${y1}" r=".8"/><circle cx="${x2}" cy="${y2}" r=".8"/>`;
      })
      .join("")}
  </svg>`;

function frames() {
  const p1 = pts("p1"), p2 = pts("p2"), s1 = pts("s1"), s2 = pts("s2"), hitl = pts("hitl"), res = pts("result");
  return [
    {
      id: "HERO", time: "0–6 dtk", img: "../hero-v2/hero-desktop.webp",
      overlay:
        `<div class="headline">Pasokan tepat waktu.<span>Usaha terus berjalan.</span><div><i>Coba demo</i><i class="ghost">Pelajari cara kerja</i></div></div>` +
        pin(hero.roofA, "Toko A", true) + pin(hero.roofB, "Toko B") + pin(hero.roofC, "Toko C") + pin(hero.warehouse, "Gudang distributor"),
      camera: "Tiga perempat, seluruh jaringan. Dolly masuk pelan sekitar 4%.",
      text: "Tagline, dua tombol, nama toko dan gudang.",
      motion: "Rute gudang ke toko menyala tipis sekali. Tidak menahan tombol.",
      next: "Kamera mendekat ke Toko A.",
    },
    {
      id: "P1 · masalah", time: "6–9 dtk", img: "frame-p1.webp",
      overlay:
        pin(p1.roofA, "Toko A", true) +
        card({ name: "Toko A", badge: "Stok menipis", amber: true,
          lines: [`Sisa ${A.stock} unit · terjual ${A.demand} per hari`], on: now.a, move: `Jadwal tiba <b>H${now.a}</b>`,
          style: "left:3%;top:30%" }),
      camera: "Dolly mendekati Toko A sampai rak kosongnya terbaca.",
      text: `${A.stock} unit, ${A.demand} unit per hari, tiba H${now.a}.`,
      motion: "Kartu kalender muncul, lalu lencana amber.",
      next: "Pan ke kanan menuju Toko B.",
    },
    {
      id: "P2 · kondisi toko lain", time: "9–12 dtk", img: "frame-p2.webp",
      overlay:
        pin(p2.roofB, "Toko B") +
        card({ name: "Toko B", badge: "Rak hampir penuh",
          lines: [`${ab.partnerStock} dari ${ab.partnerCapacity} unit · terjual ${ab.partnerDemand} per hari`, `<strong>Kiriman H${now.partner} melebihi rak ${base.excessPartner} unit</strong>`],
          on: now.partner, move: `Jadwal tiba <b>H${now.partner}</b>`, style: "right:3%;top:30%" }),
      camera: "Pan dengan jarak dan sudut yang sama seperti P1.",
      text: `${ab.partnerStock} unit, ${ab.partnerDemand} unit per hari, tiba H${now.partner}.`,
      motion: "Kartu B muncul. B tidak digambarkan memberi barang.",
      next: "Zoom keluar ke jaringan.",
    },
    {
      id: "S1 · solusi", time: "12–16 dtk", img: "frame-s1.webp",
      overlay:
        links([[s1.warehouse, s1.roofA], [s1.warehouse, s1.roofB]]) +
        pin(s1.roofA, `Toko A · H${now.a}`, true) + pin(s1.roofB, `Toko B · H${now.partner}`) + pin(s1.warehouse, "Gudang distributor") +
        `<div class="chip" style="left:3%;bottom:5%">Simulasi stok H1–H7 · mencari jadwal yang bisa ditukar<small>Garis menunjukkan data jadwal, bukan perpindahan barang</small></div>`,
      camera: "Zoom keluar dan naik, gudang serta kedua toko terlihat.",
      text: "Status simulasi dan pencarian pasangan.",
      motion: "Garis data mint tergambar dari gudang ke kedua jadwal.",
      next: "Kamera turun ke depan kedua toko.",
    },
    {
      id: "S2 · usulan", time: "16–20 dtk", img: "frame-s2.webp",
      overlay:
        card({ name: "Toko A", badge: "Stok menipis", amber: true, lines: [], on: next.a, old: now.a,
          move: `Tiba <s>H${now.a}</s> → <strong>H${next.a}</strong>`, style: "left:13%;bottom:4%" }) +
        card({ name: "Toko B", badge: "Rak hampir penuh", lines: [], on: next.partner, old: now.partner,
          move: `Tiba <s>H${now.partner}</s> → <strong>H${next.partner}</strong>`, style: "right:13%;bottom:4%" }) +
        `<div class="swap" style="left:50%;bottom:9%"><i>⇄</i><b>Belum disahkan</b></div>`,
      camera: "Menghadap depan, ruang bawah disisakan untuk dua kartu.",
      text: `Usulan pertukaran. Pesanan tetap ${data.qty} unit per toko.`,
      motion: "Dua tanggal bertukar tempat. Jumlah barang tidak berubah.",
      next: "Kamera mundur untuk menampilkan tiga pihak.",
    },
    {
      id: "HITL · persetujuan", time: "20–24 dtk", img: "frame-hitl.webp",
      overlay:
        pin(hitl.roofA, "Toko A · Setuju ✓") + pin(hitl.roofB, "Toko B · Setuju ✓") + pin(hitl.warehouse, "Distributor · Sahkan", true) +
        `<ol class="rail" style="right:3%;bottom:5%"><li class="done">Menunggu dua toko</li><li class="on">Siap disahkan</li><li>Jadwal resmi</li></ol>`,
      camera: "Lebar dan diam. Tiga pihak terlihat sekaligus.",
      text: "Setuju, Setuju, Sahkan. Server memeriksa ulang sebelum mengesahkan.",
      motion: "Tanda centang muncul satu per satu. Status maju hanya bila syarat terpenuhi.",
      next: "Mobil distributor berangkat ke Toko A.",
    },
    {
      id: "RESULT · hasil", time: "24–28 dtk", img: "frame-result.webp",
      overlay:
        pin(res.roofA, `Toko A · tiba H${next.a}`) + pin(res.roofB, `Toko B · tiba H${next.partner}`) +
        `<div class="result" style="left:3%;bottom:5%"><small>Contoh simulasi, data sintetis</small>
           <p>Kekurangan Toko A <s>${base.shortageA}</s> → <strong>${after.shortageA} unit</strong></p>
           <p>Kelebihan rak Toko B <s>${base.excessPartner}</s> → <strong>${after.excessPartner} unit</strong></p>
           <p>${safe} dari ${total} kombinasi keterlambatan tetap aman</p></div>`,
      camera: "Rendah di depan Toko A saat mobil berhenti.",
      text: "Jadwal baru dan hasil simulasi.",
      motion: "Mobil dari gudang tiba di Toko A. Rak kedua toko tetap berisi.",
      next: "Selesai, tombol Coba demo.",
    },
  ];
}

const css = `
  *{box-sizing:border-box;margin:0;padding:0}
  body{width:1400px;font-family:"Plus Jakarta Sans",system-ui,sans-serif;background:#E9ECE5;color:#212B28;padding:36px}
  h1{font-size:30px;color:#153F35;letter-spacing:-.02em}
  .sub{font-size:15px;color:#55625e;margin:6px 0 26px}
  section{display:grid;grid-template-columns:900px 1fr;gap:28px;background:#fff;border-radius:20px;padding:18px;margin-bottom:20px}
  .frame{position:relative;width:900px;height:562.5px;border-radius:12px;overflow:hidden;background:#F7F8F3}
  .frame>img{position:absolute;inset:0;width:100%;height:100%}
  h2{font-size:21px;color:#153F35}
  .time{display:inline-block;margin:6px 0 14px;font-size:13px;font-weight:700;background:#E2F0EA;color:#153F35;border-radius:99px;padding:3px 12px}
  dl{display:grid;gap:11px;font-size:14px;line-height:1.5}
  dt{font-size:12px;font-weight:700;color:#0B7E63}
  .pin{position:absolute;transform:translate(-50%,-100%);background:#fff;border-radius:99px;padding:5px 11px;font-size:12px;font-weight:700;color:#153F35;box-shadow:0 8px 20px rgba(21,63,53,.18);white-space:nowrap}
  .pin::before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:#153F35;margin-right:6px;vertical-align:1px}
  .pin.amber::before{background:#B76C21}
  .headline{position:absolute;left:4%;top:17%;font-weight:800;font-size:30px;line-height:1.1;letter-spacing:-.03em;color:#153F35}
  .headline span{display:block;color:#0B7E63}
  .headline div{display:flex;gap:8px;margin-top:14px}
  .headline i{font-style:normal;font-size:12px;letter-spacing:0;background:#153F35;color:#fff;border-radius:9px;padding:8px 14px}
  .headline i.ghost{background:transparent;color:#153F35;border:1.5px solid #153F35}
  .card{position:absolute;width:250px;background:rgba(255,255,255,.97);border-radius:16px;padding:12px 14px;font-size:12px;line-height:1.45;box-shadow:0 16px 40px rgba(16,42,35,.22)}
  .card header{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:3px}
  .card header b{font-size:15px;color:#153F35}
  .card em{font-style:normal;font-weight:700;font-size:10.5px;border-radius:99px;padding:2px 8px;background:#E2F0EA;color:#153F35}
  .card em.amber{background:#FBEBDA;color:#8a4f12}
  .card strong{color:#153F35}
  .week{display:grid;grid-template-columns:repeat(7,1fr);gap:3px;margin:8px 0 6px}
  .week span{height:24px;border-radius:6px;background:#F1F3EE;display:grid;place-items:center;font-size:10px;font-weight:700;color:#66736e}
  .week .old{background:#fff;border:1.5px dashed #B76C21;color:#8a4f12}
  .week .new{background:#153F35;color:#fff}
  .move s{color:#8a4f12}.move strong{color:#0B7E63;font-size:14px}
  .swap{position:absolute;transform:translateX(-50%);text-align:center}
  .swap i{display:grid;place-items:center;width:46px;height:46px;margin:0 auto 5px;border-radius:50%;background:#0B7E63;color:#fff;font-size:22px;font-style:normal;border:3px solid #fff}
  .swap b{display:inline-block;background:#fff;border-radius:99px;padding:3px 10px;font-size:11.5px;color:#153F35;white-space:nowrap}
  .links{position:absolute;inset:0;width:100%;height:100%}
  .links path{fill:none;stroke:#0B7E63;stroke-width:.45;stroke-dasharray:1.4 1;stroke-linecap:round}
  .links circle{fill:#9DCDB6;stroke:#0B7E63;stroke-width:.3}
  .chip,.result{position:absolute;background:rgba(255,255,255,.97);border-radius:14px;padding:11px 15px;font-size:13px;font-weight:700;color:#153F35;box-shadow:0 14px 34px rgba(16,42,35,.2)}
  .chip small,.result small{display:block;font-size:11px;font-weight:600;color:#55625e;margin-top:2px}
  .result p{font-weight:600;line-height:1.7}.result s{color:#8a4f12}.result strong{color:#0B7E63}
  .rail{position:absolute;display:flex;gap:6px;list-style:none;font-size:12px;font-weight:700}
  .rail li{background:#fff;border-radius:99px;padding:7px 14px;color:#66736e;box-shadow:0 10px 24px rgba(16,42,35,.16)}
  .rail li.done{background:#E2F0EA;color:#153F35}.rail li.on{background:#153F35;color:#fff}
`;

const html = `<!doctype html><html lang="id"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>${css}</style></head><body>
<h1>Storyboard RePasok: tujuh frame diam</h1>
<p class="sub">Animasi belum dibuat. Rentang waktu hanya acuan urutan; pengunjung bebas menggulir. Semua teks dan angka adalah HTML di atas gambar, dengan data sintetis dari simulator.</p>
${frames()
  .map(
    (f) => `<section><div class="frame"><img src="${f.img}" alt="">${f.overlay}</div>
  <div><h2>${f.id}</h2><span class="time">${f.time}</span>
  <dl><div><dt>Kamera</dt><dd>${f.camera}</dd></div><div><dt>Teks HTML</dt><dd>${f.text}</dd></div>
  <div><dt>Gerak</dt><dd>${f.motion}</dd></div><div><dt>Lanjut ke</dt><dd>${f.next}</dd></div></dl></div></section>`,
  )
  .join("\n")}
</body></html>`;

(async () => {
  fs.writeFileSync(path.join(dir, "storyboard.html"), html);
  const browser = await chromium.launch({ channel: "msedge" });
  const tab = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await tab.goto(pathToFileURL(path.join(dir, "storyboard.html")).href, { waitUntil: "networkidle" });
  await tab.evaluate(() => document.fonts.ready);
  console.log(
    JSON.stringify(
      await tab.evaluate(() => ({
        w: document.documentElement.scrollWidth,
        h: document.documentElement.scrollHeight,
        font: document.fonts.check('800 20px "Plus Jakarta Sans"'),
        broken: [...document.images].filter((i) => !i.naturalWidth).length,
      })),
    ),
  );
  await tab.screenshot({ path: path.join(dir, "storyboard.png"), fullPage: true });
  await browser.close();
})();
