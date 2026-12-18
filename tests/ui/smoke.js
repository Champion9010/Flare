// Browser smoke test for the Flare app page: load it against a running Flare (demo mode), open every view
// from the left bar and fail on any JavaScript error. Usage: node tests/ui/smoke.js <port>
// CI starts Flare with: python -m flare run --demo --ui none --no-update --port <port>
const { chromium } = require('playwright');

(async () => {
  const port = process.argv[2] || '8765';
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const errs = [];
  page.on('pageerror', (e) => errs.push('page error: ' + e.message));
  page.on('console', (m) => {
    // map tiles and other internet requests may fail on a CI machine; Flare's own code must not
    if (m.type() === 'error' && !/Failed to load resource|net::ERR_/.test(m.text())) errs.push('console: ' + m.text() + ' at ' + JSON.stringify(m.location()));
  });
  page.on('requestfailed', (r) => { if (r.url().startsWith(`http://127.0.0.1:${port}/`)) errs.push('request failed: ' + r.url()); });
  page.on('response', (r) => {
    if (r.url().startsWith(`http://127.0.0.1:${port}/`) && r.status() >= 400) errs.push(`HTTP ${r.status()}: ${r.url()}`);
  });

  await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: 'load' });
  await page.waitForTimeout(2500);
  const views = await page.$$eval('.rail .rb[data-view]', (bs) => bs.map((b) => b.dataset.view));
  if (views.length < 5) errs.push('left bar has only ' + views.length + ' views');
  for (const v of views) {
    await page.evaluate((v) => document.querySelector(`.rail .rb[data-view="${v}"]`).click(), v);
    await page.waitForTimeout(500);
    const open = await page.evaluate((v) => document.body.classList.contains('view-' + v) ||
      (v === 'home' && document.body.classList.contains('view-report')), v);
    if (!open) errs.push('view did not open: ' + v);
  }
  const missing = await page.evaluate(() => ['renderReport', 'loadLog', 'renderApp', 'showTour', 'renderHangar', 'loadBadges',
    'connect', 'applyTheme', 'showView', 'openAirport'].filter((f) => typeof window[f] !== 'function'));
  if (missing.length) errs.push('functions not defined: ' + missing.join(', '));
  await browser.close();

  console.log(`Opened ${views.length} views: ${views.join(', ')}`);
  if (errs.length) {
    console.error(errs.join('\n'));
    process.exit(1);
  }
  console.log('No errors');
})().catch((e) => { console.error(e); process.exit(1); });
