// Render a stock snapshot HTML to PNG (2x, for sharing) and a one-page PDF of the same size.
// Usage: node render.cjs snapshot.html out   ->  out.png and out.pdf
// printBackground is required: without it Chromium drops the coloured boxes.
const path = require('node:path');
let chromium;
try { ({chromium} = require('playwright')); }
catch (_) { console.error('Playwright for Node is required (require("playwright")).'); process.exit(1); }
(async () => {
  const [html, out] = process.argv.slice(2);
  if (!html || !out) { console.error('Usage: node render.cjs snapshot.html out'); process.exit(1); }
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: 400, height: 600}, deviceScaleFactor: 2});
  await page.goto('file://' + path.resolve(html));
  await page.waitForTimeout(300);
  const width = await page.evaluate(() => document.body.scrollWidth);
  await page.setViewportSize({width, height: 600});
  const height = await page.evaluate(() => document.body.scrollHeight);
  await page.screenshot({path: out + '.png', fullPage: true});
  await page.pdf({path: out + '.pdf', printBackground: true, width: width + 'px', height: (height + 2) + 'px', pageRanges: '1'});
  await browser.close();
  console.log('PNG:', out + '.png'); console.log('PDF:', out + '.pdf');
})();
