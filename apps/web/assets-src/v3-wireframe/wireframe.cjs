/* Wireframe hero V3 (untuk persetujuan, bukan halaman produksi): node wireframe.cjs
 * Gambar 3D di sini masih render diam. Kontrolnya belum berfungsi. */
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { chromium } = require("@playwright/test");

const dir = __dirname;
const read = (p) => JSON.parse(fs.readFileSync(path.join(dir, p), "utf8"));
const data = read("../../src/lib/landing-scenarios.json");
const A = data.storeA;
const day = data.cases.ab.baseline.arrivalDay.a;

const at = (p) => `left:${(p.x * 100).toFixed(2)}%;top:${(p.y * 100).toFixed(2)}%`;
const pins = (pt) => `
  <span class="pin" style="${at(pt.warehouse)}">Gudang</span>
  <span class="pin amber on" style="${at(pt.A)}">Toko A</span>
  <span class="pin" style="${at(pt.B)}">Toko B</span>
  <span class="pin" style="${at(pt.C)}">Toko C</span>`;

const info = `
  <div class="info">
    <p class="who"><b>Toko A</b><em>Stok menipis</em></p>
    <p>${A.stock} dari ${A.capacity} unit · terjual ${A.demand} per hari</p>
    <p class="muted">Kiriman tiba H${day}</p>
  </div>`;

const controls = `
  <div class="controls">
    <div class="seg"><span class="on">Kondisi awal</span><span>Usulan RePasok</span></div>
    <div class="tools"><span aria-label="Putar kiri">‹</span><span aria-label="Putar kanan">›</span><span>Jeda gerak</span><span>Reset</span></div>
  </div>`;

const copy = `
  <h1>Barang harus tiba <span>sebelum rak kosong.</span></h1>
  <p class="lead">RePasok membantu toko dan distributor menemukan jadwal pasokan yang lebih aman berdasarkan kondisi stok, kebutuhan penjualan, dan kapasitas penyimpanan.</p>
  <div class="actions"><a class="btn">Coba simulasi</a><a class="btn ghost">Lihat cara kerja</a></div>`;

const css = `
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:"Plus Jakarta Sans",system-ui,sans-serif;background:#102923;color:#F6F7EF}
  header{display:flex;align-items:center;height:72px;padding:0 72px;border-bottom:1px solid rgba(246,247,239,.1);position:relative;z-index:5}
  .brand{font-weight:800;font-size:23px;letter-spacing:-.03em}
  nav{display:flex;gap:34px;margin-left:auto;margin-right:34px;font-size:14.5px;font-weight:500;color:rgba(246,247,239,.78)}
  .btn{display:inline-flex;align-items:center;justify-content:center;height:50px;padding:0 24px;border-radius:12px;background:#B8ED90;color:#102923;font-weight:700;font-size:15px;white-space:nowrap}
  .btn.ghost{background:transparent;color:#F6F7EF;border:1.5px solid rgba(246,247,239,.38)}
  header .btn{height:42px;padding:0 20px;font-size:14px}
  h1{font-weight:750;letter-spacing:-.045em;line-height:1.03}
  h1 span{color:#B8ED90}
  .lead{line-height:1.62;color:rgba(246,247,239,.76)}
  .actions{display:flex;gap:12px}
  .scene{position:relative}
  .scene img{display:block;width:100%}
  .glow{position:absolute;inset:6% 0 2% 0;background:radial-gradient(closest-side,#21483C 0%,#183A31 45%,rgba(16,41,35,0) 100%)}
  .scene img,.pin{position:relative}
  .pin{position:absolute;transform:translate(-50%,-100%);display:flex;align-items:center;gap:8px;background:#F6F7EF;color:#16362C;border-radius:99px;padding:7px 13px 7px 11px;font-size:13px;font-weight:700;white-space:nowrap;box-shadow:0 10px 26px rgba(0,0,0,.35)}
  .pin::before{content:"";width:8px;height:8px;border-radius:50%;background:#187D59}
  .pin.amber::before{background:#B96B22}
  .pin.on{outline:3px solid #F5BA70;outline-offset:2px}
  .info{background:#F6F7EF;color:#16362C;border-radius:16px;padding:14px 16px;font-size:13px;line-height:1.55;box-shadow:0 18px 44px rgba(0,0,0,.35)}
  .info .who{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-bottom:4px}
  .info b{font-size:16px}
  .info em{font-style:normal;font-weight:700;font-size:11px;background:#FBEBDA;color:#8a4f12;border-radius:99px;padding:3px 9px}
  .info .muted{color:#52645C}
  .controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
  .seg,.tools{display:flex;gap:4px;background:#183A31;border:1px solid rgba(246,247,239,.14);border-radius:12px;padding:4px}
  .seg span,.tools span{display:flex;align-items:center;justify-content:center;min-width:44px;height:36px;padding:0 13px;border-radius:9px;font-size:13px;font-weight:600;color:rgba(246,247,239,.82)}
  .seg .on{background:#F6F7EF;color:#16362C}
  .caption{font-size:12.5px;color:rgba(246,247,239,.6)}
  .note{position:absolute;font-size:11.5px;color:#102923;background:#F5BA70;border-radius:8px;padding:5px 10px;font-weight:700;z-index:6}

  .desktop{width:1440px;height:900px;overflow:hidden;position:relative}
  .desktop .copy{position:absolute;left:72px;top:204px;width:540px;display:grid;gap:26px;z-index:3}
  .desktop h1{font-size:74px}
  .desktop .lead{font-size:17px;max-width:460px}
  .desktop .scene{position:absolute;left:566px;top:62px;width:874px}
  .desktop .info{position:absolute;right:26px;top:652px;width:258px;z-index:4}
  .desktop .controls{position:absolute;left:640px;bottom:58px;z-index:4}
  .desktop .caption{position:absolute;left:640px;bottom:26px}
  .desktop .note{right:40px;top:92px}

  .mobile header{padding:0 20px;height:62px;gap:14px}
  .mobile .menu{margin-left:auto;font-size:14px;font-weight:700}
  .mobile header .btn{height:40px;padding:0 15px}
  .mobile .copy{padding:22px 20px 0;display:grid;gap:16px}
  .mobile h1{font-size:40px}
  .mobile .lead{font-size:15.5px}
  .mobile .actions .btn{height:48px;padding:0 18px;font-size:14.5px}
  .mobile .scene{margin-top:14px}
  .mobile .pin{font-size:11px;padding:5px 9px 5px 8px;gap:6px}
  .mobile .pin::before{width:6px;height:6px}
  .mobile .under{padding:6px 14px 20px;display:grid;gap:10px}
  .mobile .controls{display:grid;gap:8px}
  .mobile .seg span{flex:1}
  .mobile .tools span{flex:1;white-space:nowrap;padding:0 6px}
  .mobile .tools span:nth-child(-n+2){flex:0 0 48px}
  .mobile .note{position:static;justify-self:start}
`;

const page = (cls, body) => `<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>${css}</style></head><body class="${cls}">${body}</body></html>`;

const desktop = page(
  "desktop",
  `<header><span class="brand">RePasok</span><nav><a>Tantangan</a><a>Cara kerja</a><a>Simulasi</a><a>Kendali AI</a></nav><a class="btn">Coba demo</a></header>
   <div class="copy">${copy}</div>
   <div class="scene"><div class="glow"></div><img src="stage-desktop.webp" alt="">${pins(read("stage-desktop.json"))}</div>
   ${info}${controls}
   <p class="caption">Contoh jaringan distribusi · Data sintetis</p>
   <span class="note">Wireframe: gambar 3D masih render diam</span>`,
);
const mobile = page(
  "mobile",
  `<header><span class="brand">RePasok</span><span class="menu">Menu</span><a class="btn">Coba demo</a></header>
   <div class="copy">${copy}</div>
   <div class="scene"><div class="glow"></div><img src="stage-mobile.webp" alt="">${pins(read("stage-mobile.json"))}</div>
   <div class="under">${controls}${info}<p class="caption">Contoh jaringan distribusi · Data sintetis</p>
   <span class="note">Wireframe: gambar 3D masih render diam</span></div>`,
);

(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  for (const [name, html, width, height, scale] of [["desktop", desktop, 1440, 900, 1], ["mobile", mobile, 390, 844, 2]]) {
    const file = path.join(dir, `wireframe-${name}.html`);
    fs.writeFileSync(file, html);
    const tab = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale });
    await tab.goto(pathToFileURL(file).href, { waitUntil: "networkidle" });
    await tab.evaluate(() => document.fonts.ready);
    console.log(
      name,
      JSON.stringify(
        await tab.evaluate(() => ({
          w: document.documentElement.scrollWidth,
          h: document.documentElement.scrollHeight,
          font: document.fonts.check('750 20px "Plus Jakarta Sans"'),
          h1: Math.round(document.querySelector("h1").getBoundingClientRect().height),
        })),
      ),
    );
    await tab.screenshot({ path: path.join(dir, `wireframe-${name}.png`), fullPage: true });
  }
  await browser.close();
})();
