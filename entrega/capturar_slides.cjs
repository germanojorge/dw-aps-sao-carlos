// Captura cada slide da apresentação em JPEG 1920×1080 (uso: node capturar_slides.cjs <html> <pasta> <puppeteer>)
const puppeteer = require(process.argv[4]);
(async () => {
  const b = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/chromium', args: ['--no-sandbox'] });
  const p = await b.newPage();
  await p.setViewport({ width: 1920, height: 1080 });
  await p.goto('file://' + process.argv[2], { waitUntil: 'networkidle0' });
  const n = await p.evaluate(() => document.querySelectorAll('.slide').length);
  for (let i = 0; i < n; i++) {
    await p.evaluate(i => deck.show(i), i);
    await new Promise(r => setTimeout(r, 2200));          // espera as animações de entrada terminarem
    await p.screenshot({ path: `${process.argv[3]}/slide_${String(i + 1).padStart(2, '0')}.jpg`, type: 'jpeg', quality: 90 });
  }
  console.log(n);
  await b.close();
})();
