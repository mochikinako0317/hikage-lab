// Screenshots + basic checks. Run with a static server on :8792 in web/dist.  node tools/shot.cjs <outdir>
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const errs = [];
  for (const [w, h, name] of [[1280, 900, 'desk'], [400, 860, 'phone']]) {
    const p = await b.newPage({ viewport: { width: w, height: h } });
    p.on('pageerror', e => errs.push(name + ': ' + e.message));
    p.on('console', m => { if (m.type() === 'error') errs.push(name + ' console: ' + m.text()); });
    await p.goto('http://127.0.0.1:8792/index.html');
    await p.waitForFunction(() => document.getElementById('cres').textContent.length > 0, null, { timeout: 30000 });
    await p.waitForTimeout(1200);
    await p.screenshot({ path: `${process.argv[2]}/${name}.png` });
    await p.screenshot({ path: `${process.argv[2]}/${name}_full.png`, fullPage: true });
    for (const c of (await p.$$('#chips .chip')).slice(0, 5)) {
      await c.click(); await p.waitForTimeout(150);
      console.log(name, await p.textContent('#cnm'), '|', await p.textContent('#cmeta'), '|', await p.textContent('#cres'));
    }
    for (const v of ['0', '50', '170']) {
      await p.fill('#day', v); await p.dispatchEvent('#day', 'input');
      console.log(name, 'day', v, await p.textContent('#cres'));
    }
    const sw = await p.evaluate(() => document.documentElement.scrollWidth);
    console.log(name, 'scrollWidth', sw);
  }
  console.log('errors', errs);
  await b.close();
})();
