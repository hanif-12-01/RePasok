// Rekam gambar diam panggung (poster) dari model 3D yang sama dengan halaman, lengkap dengan titik labelnya.
//   node assets-src/poster.cjs [alamat] <folder-hasil>
// Jalankan setelah network.glb, kamera (VIEWS), atau cahaya berubah. Hasil PNG diubah ke WebP lewat langkah di
// docs/landing-aset.md; posters.json langsung ditulis ke public/landing/v3.
const { chromium } = require("@playwright/test");
const fs = require("fs");
const path = require("path");

const [url = "http://localhost:3000", out = "."] = process.argv.slice(2);
const SIZE = { desktop: [1600, 1200, 1440, 900], mobile: [1170, 960, 390, 844] };
const source = fs.readFileSync(path.join(__dirname, "../src/components/landing/network.ts"), "utf8");
const HALF_FILM = 18 / 70;

/** Sama dengan project() di network.ts. */
function project(view, aspect, [x, y, z]) {
  const [az, el] = [(view.az * Math.PI) / 180, (view.el * Math.PI) / 180];
  const [dx, dy, dz] = [x - view.target[0], y - view.target[1], z - view.target[2]];
  const back = dx * Math.sin(az) + dz * Math.cos(az);
  const depth = view.width / (2 * HALF_FILM) - (dy * Math.sin(el) + back * Math.cos(el));
  const right = dx * Math.cos(az) - dz * Math.sin(az);
  const up = dy * Math.cos(el) - back * Math.sin(el);
  return { cx: 0.5 + right / depth / HALF_FILM / 2, cy: 0.5 - ((up / depth / HALF_FILM) * aspect) / 2 };
}

(async () => {
  const views = eval(`({${source.match(/export const VIEWS = \{([\s\S]*?)\} as const/)[1]}})`);
  const centres = Object.fromEntries(
    [...source.matchAll(/^  (warehouse|A|B|C): \{.*?centre: (\[[^\]]+\])/gm)].map(([, id, at]) => [id, JSON.parse(at)]),
  );
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL ?? "msedge" });
  const posters = {};
  for (const [name, [w, h, vw, vh]] of Object.entries(SIZE)) {
    const probe = await browser.newPage({ viewport: { width: vw, height: vh } });
    await probe.goto(url);
    const film = await probe.locator("section[aria-labelledby=judul] [data-stage]").boundingBox();
    await probe.close();
    const page = await browser.newPage({
      viewport: { width: vw, height: vh },
      deviceScaleFactor: Math.min(3.2, (w / film.width) * 1.25),
      reducedMotion: "reduce",
    });
    await page.goto(url);
    const hero = page.locator("section[aria-labelledby=judul]");
    await hero.locator("[data-stage-3d=true]").waitFor({ timeout: 40000 });
    await page.waitForTimeout(1500);
    posters[name] = await hero.locator("[data-stage]").evaluate((stage) => {
      const box = stage.getBoundingClientRect();
      const ids = { Gudang: "warehouse", "Toko A": "A", "Toko B": "B", "Toko C": "C" };
      return Object.fromEntries(
        [...stage.querySelectorAll("div[data-turn] button")].map((pin) => {
          const at = pin.getBoundingClientRect();
          const id = ids[Object.keys(ids).find((key) => pin.textContent.startsWith(key))];
          return [id, { x: (at.left + at.width / 2 - box.left) / box.width, y: (at.bottom - box.top) / box.height }];
        }),
      );
    });
    for (const [id, point] of Object.entries(posters[name])) {
      Object.assign(point, project(views[name], w / h, centres[id]));
      for (const key of Object.keys(point)) point[key] = Number(point[key].toFixed(4));
    }
    // sisakan kanvasnya saja di atas latar tembus pandang
    await page.addStyleTag({
      content:
        "*,*::before,*::after{background:transparent!important;box-shadow:none!important;border-color:transparent!important}" +
        "body *{visibility:hidden!important}canvas{visibility:visible!important;mask:none!important}",
    });
    await page.waitForTimeout(300);
    const clip = await hero.locator("[data-stage]").boundingBox();
    await page.screenshot({ path: path.join(out, `poster-${name}.png`), clip, omitBackground: true });
    await page.close();
  }
  await browser.close();
  fs.writeFileSync(path.join(__dirname, "../public/landing/v3/posters.json"), JSON.stringify(posters, null, 2) + "\n");
  console.log(JSON.stringify(posters));
})();
