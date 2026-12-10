// Zoom on a dark settlement and click its dot.
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1280, height: 900 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto('http://127.0.0.1:8792/index.html');
  await p.waitForFunction(() => document.getElementById('cres').textContent.length > 0);
  await p.click('#chips .chip:nth-child(5)'); await p.waitForTimeout(200);       // select something else first
  const pos = await p.evaluate(() => {
    const cv = document.getElementById('map'), r = cv.getBoundingClientRect(), D = window.__D;
    return { left: r.left, top: r.top, w: r.width };
  });
  await p.locator('#map').scrollIntoViewIfNeeded(); await p.waitForTimeout(200);
  const box = await p.locator('#map').boundingBox();
  // target: 元村町 (141.166, 41.821) in map coords
  const m = { lon0: 128.6, lat0: 30.9, lon1: 146.0, lat1: 45.6 };
  const k = Math.cos((m.lat0 + m.lat1) / 2 * Math.PI / 180), W = box.width, H = W * (m.lat1 - m.lat0) / ((m.lon1 - m.lon0) * k);
  const x = box.x + (141.16631 - m.lon0) / (m.lon1 - m.lon0) * W, y = box.y + (m.lat1 - 41.82074) / (m.lat1 - m.lat0) * H;
  console.log('box', JSON.stringify(box), 'xy', x, y, 'H', H, await p.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return e && (e.id || e.tagName); }, [x, y]));
  await p.mouse.move(x, y); for (let i = 0; i < 6; i++) { await p.mouse.wheel(0, -300); await p.waitForTimeout(80); }
  await p.mouse.click(x, y); await p.waitForTimeout(300);
  console.log('picked', await p.textContent('#cnm'), '| hash', await p.evaluate(() => location.hash));
  await p.locator('.mapbox').screenshot({ path: process.argv[2] + '/map_zoom.png' });
  console.log('errors', errs); await b.close();
})();
