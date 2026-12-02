// Render the card HTML to PNG (2x, for sharing) and a one-page PDF of the same size.
// Usage: node render.cjs tarjeta.html salida   ->  salida.png and salida.pdf
// printBackground is required: without it Chromium drops the colored boxes and pills.
// Web fonts may not load in a sandbox; the CSS falls back to Poppins / Liberation Sans.
const path = require('node:path');
let chromium;
try { ({chromium} = require('playwright')); }
catch (_) { console.error('Playwright for Node is required (require("playwright")).'); process.exit(1); }
(async () => {
  const [html, out] = process.argv.slice(2);
  if (!html || !out) { console.error('Uso: node render.cjs tarjeta.html salida'); process.exit(1); }
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: 1260, height: 700}, deviceScaleFactor: 2});
  await page.goto('file://' + path.resolve(html));
  await page.waitForTimeout(400);
  const overflow = await page.evaluate(() => Math.ceil(document.querySelector('.foot').getBoundingClientRect().bottom) - 700);
  if (overflow > 2) console.warn(`AVISO: el contenido sobresale ${overflow}px; acorta textos o filas.`);
  await page.screenshot({path: out + '.png', clip: {x: 0, y: 0, width: 1260, height: 700}});
  await page.pdf({path: out + '.pdf', printBackground: true, width: '1260px', height: '700px', pageRanges: '1'});
  await browser.close();
  console.log('PNG:', out + '.png'); console.log('PDF:', out + '.pdf');
})();
