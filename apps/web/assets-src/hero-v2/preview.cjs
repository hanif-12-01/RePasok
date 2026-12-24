/* Pratinjau hero baru (bukan halaman produksi): node preview.cjs
 * Menyusun mockup.html dari render + titik anchor, lalu memotretnya dengan Edge terpasang. */
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { chromium } = require("@playwright/test");

const dir = __dirname;
const desk = JSON.parse(fs.readFileSync(path.join(dir, "desktop.anchors.json"), "utf8"));
const mob = JSON.parse(fs.readFileSync(path.join(dir, "mobile.anchors.json"), "utf8"));

const week = (from, to) =>
  `<div class="week">${[1, 2, 3, 4, 5, 6, 7]
    .map((d) => `<span class="${d === to ? "new" : d === from ? "old" : ""}">H${d}</span>`)
    .join("")}</div>`;

const card = (cls, tone, name, fact, risk, from, to, style = "") => `
  <article class="card ${cls}" style="${style}">
    <header><b>${name}</b><em class="${tone}">${tone === "amber" ? "Stok menipis" : "Rak hampir penuh"}</em></header>
    <p>${fact}</p>
    <p class="risk ${tone}">${risk}</p>
    ${week(from, to)}
    <p class="move">Tiba <s>H${from}</s> → <strong>H${to}</strong></p>
  </article>`;

const A = (style) =>
  card("a", "amber", "Toko A", "Sisa 12 unit · terjual 4 per hari", "Kurang 12 unit sebelum barang tiba", 6, 2, style);
const B = (style) =>
  card("b", "forest", "Toko B", "30 dari 40 unit · terjual 2 per hari", "Kiriman H2 melebihi rak 6 unit", 2, 6, style);

const pct = (p) => `left:${(p.x * 100).toFixed(2)}%;top:${(p.y * 100).toFixed(2)}%`;
const pins = (a) => `
  <span class="pin amber" style="${pct(a.roofA)}">Toko A</span>
  <span class="pin forest" style="${pct(a.roofB)}">Toko B</span>
  <span class="pin" style="${pct({ x: a.roofC.x, y: Math.max(a.roofC.y, 0.1) })}">Toko C</span>
  <span class="pin" style="${pct({ x: a.warehouse.x, y: Math.max(a.warehouse.y, 0.1) })}">Gudang distributor</span>`;

const nav = (compact) => `
  <header class="nav">
    <span class="brand">RePasok</span>
    ${compact ? "" : '<nav><a>Cara kerja</a><a>Teknologi</a><a class="soon">Masuk <small>segera</small></a></nav>'}
    <a class="btn">Coba demo</a>
  </header>`;

const copy = `
  <h1>Pasokan tepat waktu. <span>Usaha terus berjalan.</span></h1>
  <p class="lead">Agen AI untuk membantu toko dan distributor menyusun ulang jadwal pasokan.</p>
  <div class="actions"><a class="btn">Coba demo</a><a class="btn ghost">Pelajari cara kerja</a></div>
  <p class="note">Contoh data sintetis. Usulan jadwal belum disahkan.</p>`;

const css = `
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:"Plus Jakarta Sans",system-ui,sans-serif;background:#F7F8F3;color:#212B28}
  .nav{display:flex;align-items:center;gap:40px;height:76px;padding:0 80px;position:relative;z-index:3}
  .brand{font-weight:800;font-size:24px;color:#153F35;letter-spacing:-.02em}
  .nav nav{display:flex;gap:32px;margin-left:auto;font-size:15px;color:#153F35}
  .soon{color:#55625e}.soon small{font-size:11px;border:1px solid #cfd6cf;border-radius:99px;padding:1px 7px}
  .btn{display:inline-flex;align-items:center;height:48px;padding:0 22px;border-radius:12px;background:#153F35;color:#fff;font-weight:700;font-size:15px;white-space:nowrap}
  .btn.ghost{background:rgba(247,248,243,.7);color:#153F35;border:1.5px solid #153F35}
  h1{color:#153F35;font-weight:800;letter-spacing:-.035em;line-height:1.06}
  h1 span{color:#0B7E63;display:block}
  .lead{line-height:1.55;color:#33403c}
  .actions{display:flex;gap:12px}
  .note{font-size:13px;color:#55625e}
  .pin{position:absolute;transform:translate(-50%,-100%);background:#fff;border-radius:99px;padding:7px 13px 7px 12px;font-size:13px;font-weight:700;color:#153F35;box-shadow:0 8px 22px rgba(21,63,53,.16);white-space:nowrap;display:flex;align-items:center;gap:7px}
  .pin::before{content:"";width:8px;height:8px;border-radius:50%;background:#153F35}
  .pin.amber::before{background:#B76C21}
  .card{background:rgba(255,255,255,.97);border-radius:18px;padding:14px 16px 12px;box-shadow:0 18px 44px rgba(16,42,35,.22);font-size:12.5px}
  .card header{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px}
  .card header b{font-size:16px;color:#153F35}
  .card em{font-style:normal;font-weight:700;font-size:11px;border-radius:99px;padding:3px 9px}
  .card em.amber{background:#FBEBDA;color:#8a4f12}.card em.forest{background:#E2F0EA;color:#153F35}
  .card p{line-height:1.45;color:#46534f}
  .card .risk{font-weight:700}.risk.amber{color:#8a4f12}.risk.forest{color:#153F35}
  .week{display:grid;grid-template-columns:repeat(7,1fr);gap:4px;margin:9px 0 7px}
  .week span{height:26px;border-radius:7px;background:#F1F3EE;display:grid;place-items:center;font-size:10.5px;font-weight:700;color:#66736e}
  .week .old{background:#fff;border:1.5px dashed #B76C21;color:#8a4f12}
  .week .new{background:#153F35;color:#fff}
  .move{font-size:13px}.move s{color:#8a4f12}.move strong{color:#0B7E63;font-size:15px}
  .swap{position:absolute;transform:translate(-50%,-50%);text-align:center;z-index:2}
  .swap i{display:grid;place-items:center;width:54px;height:54px;margin:0 auto 6px;border-radius:50%;background:#0B7E63;color:#fff;font-size:26px;font-style:normal;box-shadow:0 10px 26px rgba(11,126,99,.4);border:3px solid #fff}
  .swap b{display:inline-block;background:#fff;border-radius:99px;padding:4px 11px;font-size:11.5px;color:#153F35;white-space:nowrap}

  .desktop .stage{position:relative;width:1440px;height:900px;overflow:hidden}
  .desktop .stage>img{position:absolute;inset:0;width:1440px;height:900px}
  .desktop .copy{position:absolute;left:80px;top:150px;width:640px;display:grid;gap:22px}
  .desktop .lead{max-width:450px}
  .desktop h1{font-size:56px}
  .desktop .lead{font-size:18px}
  .desktop .card{position:absolute;width:262px;transform:translate(-50%,-50%)}

  .mobile .nav{padding:0 20px;height:68px;justify-content:space-between}
  .mobile .nav .btn{height:40px;padding:0 16px;font-size:14px}
  .mobile .copy{padding:14px 20px 0;display:grid;gap:14px}
  .mobile h1{font-size:32px}
  .mobile .lead{font-size:16px}
  .mobile .actions .btn{height:46px;padding:0 17px;font-size:14px}
  .mobile .visual{position:relative;width:390px;height:488px;margin-top:8px}
  .mobile .visual img{width:390px;height:488px;display:block;-webkit-mask-image:linear-gradient(transparent,#000 9%,#000 94%,transparent);mask-image:linear-gradient(transparent,#000 9%,#000 94%,transparent)}
  .mobile .pin{font-size:12px;padding:5px 10px}
  .mobile .cards{position:relative;display:grid;grid-template-columns:1fr 1fr;gap:10px;padding:0 14px 26px;margin-top:-34px}
  .mobile .card{padding:11px 10px 10px;font-size:11px}
  .mobile .card header{display:block}.mobile .card header b{display:block;margin-bottom:4px}
  .mobile .card em{display:inline-block;font-size:10px;padding:2px 7px}
  .mobile .week{gap:2px}.mobile .week span{height:20px;font-size:8.5px;border-radius:5px}
  .mobile .swap{left:50%;top:-2px}.mobile .swap i{width:44px;height:44px;font-size:21px;margin:0}
  .mobile .swap b{display:none}
`;

const page = (cls, body) => `<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>${css}</style></head><body class="${cls}">${body}</body></html>`;

const swap = (style) => `<div class="swap" style="${style}"><i>⇄</i><b>Usulan tukar giliran</b></div>`;

const desktop = page(
  "desktop",
  `<div class="stage"><img src="hero-desktop.webp" alt="">
     ${nav(false)}<div class="copy">${copy}</div>${pins(desk)}
     ${A(pct(desk.cardA))}${B(pct(desk.cardB))}${swap(pct(desk.swap))}
   </div>`,
);
const mobile = page(
  "mobile",
  `${nav(true)}<div class="copy">${copy}</div>
   <div class="visual"><img src="hero-mobile.webp" alt="">${pins(mob)}</div>
   <div class="cards">${A("")}${B("")}${swap("")}</div>`,
);

(async () => {
  fs.writeFileSync(path.join(dir, "mockup-desktop.html"), desktop);
  fs.writeFileSync(path.join(dir, "mockup-mobile.html"), mobile);
  const browser = await chromium.launch({ channel: "msedge" });
  for (const [name, width, height, scale] of [["desktop", 1440, 900, 1.5], ["mobile", 390, 844, 2]]) {
    const tab = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale });
    await tab.goto(pathToFileURL(path.join(dir, `mockup-${name}.html`)).href, { waitUntil: "networkidle" });
    await tab.evaluate(() => document.fonts.ready);
    const report = await tab.evaluate(() => {
      const box = (s) => [...document.querySelectorAll(s)].map((e) => {
        const r = e.getBoundingClientRect();
        return [s, Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)];
      });
      return {
        scrollW: document.documentElement.scrollWidth,
        scrollH: document.documentElement.scrollHeight,
        font: document.fonts.check('800 20px "Plus Jakarta Sans"'),
        boxes: [...box(".copy"), ...box(".card"), ...box(".swap"), ...box(".pin")],
      };
    });
    console.log(name, JSON.stringify(report));
    await tab.screenshot({ path: path.join(dir, `preview-${name}.png`), fullPage: true });
  }
  await browser.close();
})();
