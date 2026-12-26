// The icons and the card for shared links: node studio/brand.js (needs Playwright and the finished pictures in web/art)
const { chromium } = require("playwright"), fs = require("fs"), path = require("path");
const web = path.join(__dirname, "..", "web"), file = (name) => fs.readFileSync(path.join(web, name));
const inline = (name, kind) => `data:${kind};base64,${file(name).toString("base64")}`;

(async () => {
  const browser = await chromium.launch(), mark = inline("brand/mark.svg", "image/svg+xml");
  for (const size of [180, 192, 512]) {
    const page = await browser.newPage({ viewport: { width: size, height: size } });
    await page.setContent(`<body style="margin:0;background:#053a25"><img src="${mark}" style="display:block;width:100vw">`);
    await page.locator("img").evaluate((image) => image.decode());
    await page.screenshot({ path: path.join(web, `brand/icon-${size}.png`) });
    await page.close();
  }
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 } }), spots = JSON.parse(file("art/cast.json"));
  const figure = (name, left, wide) => {
    const eyes = spots[name].cast.map((face) => face.eyes.map(([x, y, rx, ry]) => { const r = 56 * Math.min(rx, ry); return `<circle cx="${x * 100 - r * 0.35}" cy="${y * 100}" r="${r}" fill="#14201b"/><circle cx="${x * 100 - r * 0.65}" cy="${y * 100 - r * 0.38}" r="${r * 0.3}" fill="#fff"/>`; }).join("") + (([x, y, w]) => `<path d="M${(x - w) * 100} ${y * 100}Q${x * 100} ${(y + w * 0.95) * 100} ${(x + w) * 100} ${y * 100}" fill="none" stroke="${face.skin === "#10241c" ? "#9fe3c0" : "#4a1c17"}" stroke-width=".95" stroke-linecap="round"/>`)(face.mouth)).join("");
    return `<div style="position:absolute;left:${left}px;bottom:-34px;width:${wide}px"><img src="${inline(`art/cast/${name}.webp`, "image/webp")}" style="display:block;width:100%"><svg viewBox="0 0 100 133.33" style="position:absolute;inset:0">${eyes}</svg></div>`;
  };
  await page.setContent(`<style>@font-face{font-family:B;src:url(${inline("art/BricolageGrotesque.woff2", "font/woff2")});font-weight:200 800}@font-face{font-family:D;src:url(${inline("art/DMSans_400Regular.woff2", "font/woff2")})}</style>
<body style="margin:0;position:relative;height:630px;overflow:hidden;background:linear-gradient(180deg,#fff 40%,#ddf3e7);color:#0a1f16;font-family:D">
${figure("malvolio", 560, 330)}${figure("titania", 745, 330)}${figure("agent", 920, 330)}
<div style="position:absolute;left:64px;top:56px;display:flex;align-items:center;gap:18px;font:780 38px B;letter-spacing:-.035em"><img src="${mark}" style="width:74px">Securi Fu</div>
<p style="position:absolute;left:64px;top:206px;margin:0;width:600px;font:780 78px/.98 B;letter-spacing:-.045em">Security training you can talk to</p>
<p style="position:absolute;left:64px;top:424px;margin:0;width:500px;font:400 27px/1.4 D;color:#2b4438">Awareness, secure coding, application security, DevSecOps, cloud, SecOps, AI security. One teacher for each subject, for people and for AI agents.</p>`);
  await page.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map((image) => image.decode())]));
  await page.screenshot({ path: path.join(web, "brand/card.jpg"), type: "jpeg", quality: 86 });
  await browser.close();
})().catch((problem) => { console.error(problem); process.exit(1); });
