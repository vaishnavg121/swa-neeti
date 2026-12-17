// 60-second overview of Swa.Neeti: kinetic titles, camera zooms that follow each highlight,
// animated callouts and a lower-third caption. Writes cue times to cues.json for the sound mix.
// Runs against a local copy in offline demo mode (see scripts/demo/README.md).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const WEB = process.env.WEB || 'http://localhost:3000';
const W = 2880, H = 1620, Z = 1.5;
const INTAKE = 'I paid a security deposit of Rs 60,000 by bank transfer to my landlord in Pune under a written agreement that it would be returned within one month of vacating. I vacated on 31 January 2026 and he returned only Rs 27,000, deducting for repainting and a power bill I say I already paid.';

const FX = `
(() => { const init = () => {
  if (window.__fx) return;
  const css = document.createElement('style');
  css.textContent = \`
  :root{--brass:#C5A15B;--brass2:#DAC187;--ink:#07110F}
  html{background:#07110F}
  html{zoom:1.5}
  .fx-layer{position:fixed;inset:0;z-index:2147483640;pointer-events:none;font-family:var(--font-geist),system-ui,sans-serif}
  .fx-vig{position:fixed;inset:0;z-index:2147483639;pointer-events:none;opacity:0;transition:opacity 1.2s ease;
    background:radial-gradient(ellipse at center,transparent 45%,rgba(3,8,7,.55) 100%)}
  .fx-vig.on{opacity:1}
  /* kinetic titles */
  .fx-title{position:fixed;inset:0;z-index:2147483644;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;
    opacity:0;transition:opacity .45s ease;overflow:hidden;background:#07110F}
  .fx-title.on{opacity:1}
  .fx-title:before{content:'';position:absolute;inset:-20%;background:radial-gradient(circle at 30% 35%,rgba(197,161,91,.16),transparent 40%),
    radial-gradient(circle at 70% 70%,rgba(36,77,64,.55),transparent 45%);animation:fxdrift 9s ease-in-out infinite alternate}
  @keyframes fxdrift{to{transform:translate(4%,-3%) scale(1.08)}}
  .fx-title .in{position:relative;animation:fxpush 4.5s ease-out forwards}
  @keyframes fxpush{from{transform:scale(.97)}to{transform:scale(1.03)}}
  .fx-title .l{font:600 112px/1.08 var(--font-crimson),Georgia,serif;color:#F3EFE6;letter-spacing:-.01em}
  .fx-title .l.g .fx-w{background:linear-gradient(100deg,#B78D43,#F1DDA6 45%,#C5A15B 60%,#B78D43);-webkit-background-clip:text;background-clip:text;color:transparent;
    background-size:220% 100%;animation:fxw .8s cubic-bezier(.16,1,.3,1) forwards,fxshine 3s 1.2s ease-in-out infinite;padding:0 .04em}
  @keyframes fxshine{0%{background-position:100% 0}60%,100%{background-position:0 0}}
  .fx-title .s{margin-top:30px;font:500 34px var(--font-geist),sans-serif;color:#C8C0B0}
  .fx-title .rule{width:0;height:3px;margin:34px auto 0;background:linear-gradient(90deg,transparent,var(--brass),transparent);animation:fxrule .9s .6s ease forwards}
  @keyframes fxrule{to{width:360px}}
  .fx-title .tag{margin-top:34px;display:flex;gap:16px;justify-content:center}
  .fx-title .tag span{border:1px solid var(--brass);color:var(--brass2);border-radius:999px;padding:10px 24px;font:600 24px var(--font-geist),sans-serif;background:rgba(197,161,91,.08)}
  .fx-w{display:inline-block;opacity:0;transform:translateY(60px) rotate(2deg);filter:blur(10px);animation:fxw .8s cubic-bezier(.16,1,.3,1) forwards}
  @keyframes fxw{to{opacity:1;transform:none;filter:none}}
  .fx-strike{position:relative;display:inline-block}
  .fx-strike:after{content:'';position:absolute;left:-2%;top:55%;height:8px;width:0;background:#E08A7A;border-radius:4px;box-shadow:0 0 18px rgba(224,138,122,.6);animation:fxs .5s 1.1s cubic-bezier(.7,0,.3,1) forwards}
  @keyframes fxs{to{width:104%}}
  /* spotlight + callout */
  .fx-ring{position:fixed;z-index:2147483642;border-radius:16px;opacity:0;
    box-shadow:0 0 0 3px var(--brass2),0 0 0 9999px rgba(4,10,9,.5),0 0 40px 6px rgba(218,193,135,.45);transform:scale(1.25);
    transition:opacity .5s ease,transform .7s cubic-bezier(.16,1,.3,1)}
  .fx-ring.on{opacity:1;transform:none}
  .fx-ring:after{content:'';position:absolute;inset:-3px;border-radius:16px;border:3px solid var(--brass2);animation:fxpulse 1.6s .5s ease-out infinite}
  @keyframes fxpulse{0%{opacity:.9;transform:scale(1)}100%{opacity:0;transform:scale(1.15)}}
  .fx-pop{position:fixed;z-index:2147483643;display:flex;align-items:center;gap:18px;padding:18px 30px 18px 18px;border-radius:22px;
    background:linear-gradient(135deg,rgba(14,24,21,.92),rgba(9,19,17,.92));border:1px solid rgba(218,193,135,.55);color:#F3EFE6;
    box-shadow:0 30px 80px rgba(0,0,0,.6),inset 0 1px 0 rgba(255,255,255,.06);backdrop-filter:blur(10px);
    opacity:0;transform:translateY(24px) scale(.85);transition:opacity .45s ease,transform .7s cubic-bezier(.16,1.3,.3,1)}
  .fx-pop.on{opacity:1;transform:none}
  .fx-pop .ic{flex:none;width:64px;height:64px;border-radius:18px;display:grid;place-items:center;font-size:34px;
    background:linear-gradient(135deg,#DAC187,#B78D43);box-shadow:0 8px 24px rgba(197,161,91,.45);transform:scale(0) rotate(-20deg);transition:transform .6s .15s cubic-bezier(.2,1.6,.4,1)}
  .fx-pop.on .ic{transform:none}
  .fx-pop .t{font:700 34px/1.15 var(--font-geist),sans-serif;white-space:nowrap}
  .fx-pop .t b{color:var(--brass2)}
  .fx-pop .sub{font:500 22px/1.35 var(--font-geist),sans-serif;color:#C8C0B0;margin-top:6px;white-space:nowrap;overflow:hidden;
    clip-path:inset(0 100% 0 0);transition:clip-path 1s .55s cubic-bezier(.65,0,.35,1)}
  .fx-pop.on .sub{clip-path:inset(0 0 0 0)}
  .fx-pop .bar{position:absolute;left:18px;right:18px;bottom:0;height:3px;border-radius:3px;background:linear-gradient(90deg,var(--brass),var(--brass2));
    transform-origin:0 50%;transform:scaleX(0)}
  .fx-pop.on .bar{animation:fxtimer var(--hold,2.4s) linear forwards}
  @keyframes fxtimer{to{transform:scaleX(1)}}
  .fx-out{opacity:0!important;transform:translateY(-14px) scale(.96)!important;transition:opacity .35s ease,transform .35s ease!important}
  .fx-line{position:fixed;z-index:2147483642;height:2px;background:linear-gradient(90deg,var(--brass2),rgba(218,193,135,.3));transform-origin:0 50%;
    transform:scaleX(0);transition:transform .5s .2s cubic-bezier(.65,0,.35,1);border-radius:2px}
  .fx-line.on{transform:scaleX(1)}
  .fx-dot{position:fixed;z-index:2147483642;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;background:var(--brass2);
    box-shadow:0 0 0 6px rgba(218,193,135,.25),0 0 18px rgba(218,193,135,.8);transform:scale(0);transition:transform .4s .1s cubic-bezier(.2,1.6,.4,1)}
  .fx-dot.on{transform:none}
  .fx-spark{position:fixed;z-index:2147483643;width:8px;height:8px;margin:-4px 0 0 -4px;border-radius:50%;background:var(--brass2);
    animation:fxspark .9s cubic-bezier(.16,1,.3,1) forwards}
  @keyframes fxspark{0%{opacity:1;transform:translate(0,0) scale(1)}100%{opacity:0;transform:translate(var(--dx),var(--dy)) scale(.2)}}
  /* chapter chip */
  .fx-chip{position:fixed;z-index:2147483643;right:48px;top:36px;display:flex;align-items:center;gap:14px;padding:10px 20px 10px 12px;border-radius:999px;
    background:rgba(7,17,15,.85);border:1px solid rgba(197,161,91,.5);font:600 22px var(--font-geist),sans-serif;color:#F3EFE6;
    opacity:0;transform:translateX(30px);transition:all .6s cubic-bezier(.16,1,.3,1)}
  .fx-chip.on{opacity:1;transform:none}
  .fx-chip.fx-hide{opacity:0!important}
  .fx-chip .n{background:var(--brass);color:var(--ink);border-radius:999px;padding:4px 12px;font-variant-numeric:tabular-nums}
  #fx-cursor{position:fixed;z-index:2147483647;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;background:rgba(218,193,135,.35);
    border:2px solid #F3EFE6;box-shadow:0 4px 14px rgba(0,0,0,.4);pointer-events:none;left:-60px;top:-60px;transition:transform .15s}
  #fx-cursor.d{transform:scale(.6);background:rgba(218,193,135,.8)}
  .fx-count{font-variant-numeric:tabular-nums}
  \`;
  document.documentElement.appendChild(css);
  const Z = 1.5, VW = () => innerWidth / Z, VH = () => innerHeight / Z;
  // The app positions its docked composer from getBoundingClientRect, which ignores the page zoom used for recording.
  const fixDock = () => document.querySelectorAll('[data-docked]').forEach(n => { if (n.dataset.fxfix === n.style.left) return;
    const l = parseFloat(n.style.left), w = parseFloat(n.style.width); if (isNaN(l)) return;
    n.style.left = (l / Z) + 'px'; if (!isNaN(w)) n.style.width = (w / Z) + 'px'; n.dataset.fxfix = n.style.left; });
  new MutationObserver(fixDock).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['style', 'data-docked'], childList: true });
  const el = (c, p) => { const n = document.createElement('div'); n.className = c; (p || document.documentElement).appendChild(n); return n; };
  const vig = el('fx-vig'); const layer = el('fx-layer'); const chip = el('fx-chip', layer);
  const cur = document.createElement('div'); cur.id = 'fx-cursor'; document.documentElement.appendChild(cur);
  addEventListener('mousemove', e => { cur.style.left = e.clientX / Z + 'px'; cur.style.top = e.clientY / Z + 'px'; }, true);
  addEventListener('mousedown', () => cur.classList.add('d'), true);
  addEventListener('mouseup', () => cur.classList.remove('d'), true);
  const words = (t, d0) => t.split(' ').map((w, i) => '<span class="fx-w" style="animation-delay:' + (d0 + i * 0.08).toFixed(2) + 's">' + w + '</span>').join(' ');
  const spark = (x, y) => { for (let i = 0; i < 14; i++) { const s = el('fx-spark', layer); const a = i / 14 * Math.PI * 2, r = 50 + Math.random() * 50;
    s.style.left = x + 'px'; s.style.top = y + 'px'; s.style.setProperty('--dx', Math.cos(a) * r + 'px'); s.style.setProperty('--dy', Math.sin(a) * r + 'px'); setTimeout(() => s.remove(), 1000); } };
  window.__fx = {
    title(lines, sub, tags) {
      const old = [...layer.querySelectorAll('.fx-title')]; setTimeout(() => old.forEach(n => n.remove()), 600);
      const t = el('fx-title', layer); let d = 0.15, h = '<div class="in">';
      for (const l of lines) { h += '<div class="l' + (l.g ? ' g' : '') + '">' + (l.strike ? '<span class="fx-strike">' + words(l.t, d) + '</span>' : words(l.t, d)) + '</div>'; d += l.t.split(' ').length * 0.08 + 0.3; }
      h += '<div class="rule"></div>';
      if (sub) h += '<div class="s">' + words(sub, d + 0.1) + '</div>';
      if (tags) h += '<div class="tag">' + tags.map((x, i) => '<span class="fx-w" style="animation-delay:' + (d + 0.6 + i * 0.15) + 's">' + x + '</span>').join('') + '</div>';
      t.innerHTML = h + '</div>'; requestAnimationFrame(() => t.classList.add('on'));
    },
    untitle() { layer.querySelectorAll('.fx-title').forEach(n => { n.classList.remove('on'); setTimeout(() => n.remove(), 500); }); },
    chip(n, label) { if (!label) { chip.classList.remove('on'); return; } chip.innerHTML = '<span class="n">' + n + '</span>' + label; chip.classList.add('on'); },
    pop(target, icon, title, sub, opts) {
      opts = opts || {}; const g = el('fx-g', layer); g.style.setProperty('--hold', (opts.hold || 2.4) + 's');
      const rect = target ? (() => { const r = target.getBoundingClientRect(); return { x: r.x / Z, y: r.y / Z, w: r.width / Z, h: r.height / Z }; })() : null;
      const pad = 10; let ring;
      if (rect && opts.ring !== false) { ring = el('fx-ring', g); Object.assign(ring.style, { left: rect.x - pad + 'px', top: rect.y - pad + 'px', width: rect.w + pad * 2 + 'px', height: rect.h + pad * 2 + 'px' }); }
      const p = el('fx-pop', g); p.innerHTML = '<div class="ic">' + icon + '</div><div><div class="t">' + title + '</div>' + (sub ? '<div class="sub">' + sub + '</div>' : '') + '</div><div class="bar"></div>';
      const pw = p.offsetWidth, ph = p.offsetHeight; let side = opts.side;
      if (!side && rect) side = rect.x + rect.w + pw + 140 < VW() ? 'right' : rect.x - pw - 140 > 0 ? 'left' : rect.y - ph - 120 > 0 ? 'top' : 'bottom';
      let px, py, ax, ay;
      if (!rect) { px = (VW() - pw) / 2; py = VH() - ph - 90; }
      else if (side === 'right') { ax = rect.x + rect.w + pad; ay = rect.y + Math.min(rect.h / 2, 50); px = ax + 100; py = ay - ph / 2; }
      else if (side === 'left') { ax = rect.x - pad; ay = rect.y + Math.min(rect.h / 2, 50); px = ax - 100 - pw; py = ay - ph / 2; }
      else if (side === 'bottom') { ax = rect.x + rect.w / 2; ay = rect.y + rect.h + pad; px = ax - pw / 2; py = ay + 80; }
      else { ax = rect.x + rect.w / 2; ay = rect.y - pad; px = ax - pw / 2; py = ay - 80 - ph; }
      px = Math.max(40, Math.min(VW() - pw - 40, px)); py = Math.max(110, Math.min(VH() - ph - 40, py));
      p.style.left = px + 'px'; p.style.top = py + 'px';
      let line, dot;
      if (rect && opts.line !== false) {
        const bx = side === 'right' ? px : side === 'left' ? px + pw : px + pw / 2, by = side === 'right' || side === 'left' ? py + ph / 2 : side === 'bottom' ? py : py + ph;
        line = el('fx-line', g); Object.assign(line.style, { left: ax + 'px', top: ay + 'px', width: Math.hypot(bx - ax, by - ay) + 'px', rotate: Math.atan2(by - ay, bx - ax) + 'rad' });
        dot = el('fx-dot', g); Object.assign(dot.style, { left: ax + 'px', top: ay + 'px' });
      }
      requestAnimationFrame(() => requestAnimationFrame(() => { [ring, p, line, dot].forEach(n => n && n.classList.add('on')); spark(px + 50, py + ph / 2); }));
      if (opts.count) { const c = p.querySelector('.fx-count'); const end = +c.dataset.to; const t0 = performance.now() + 300;
        const tick = n => { const k = Math.max(0, Math.min(1, (n - t0) / 1600)); c.textContent = Math.round(end * (1 - Math.pow(1 - k, 3))).toLocaleString('en-IN'); if (k < 1) requestAnimationFrame(tick); }; requestAnimationFrame(tick); }
    },
    clear() { layer.querySelectorAll('.fx-g').forEach(g => { g.querySelectorAll('.fx-pop,.fx-ring,.fx-line,.fx-dot').forEach(n => { n.classList.remove('on'); n.classList.add('fx-out'); }); setTimeout(() => g.remove(), 450); }); },
  };
}; if (document.documentElement && document.body) init(); else document.addEventListener('DOMContentLoaded', init); })();`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let page;
const cues = [];
const now = () => Date.now() / 1000;
const cue = (kind, extra = {}) => cues.push({ t: now(), kind, ...extra });
const fx = async (fn, ...args) => { await page.waitForFunction(() => !!window.__fx); return page.evaluate(([fn, args]) => window.__fx[fn](...args), [fn, args]); };
async function rectOf(loc) { const b = await loc.boundingBox(); return b && { x: b.x, y: b.y, w: b.width, h: b.height }; }
const union = (a, b) => { if (!a) return b; if (!b) return a; const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y); return { x, y, w: Math.max(a.x + a.w, b.x + b.w) - x, h: Math.max(a.y + a.h, b.y + b.h) - y }; };

/** Camera keyframes are applied after recording, on the sharp 2880x1620 frames. */
async function camera(loc, maxZoom = 1.6) { await page.evaluate((z) => document.querySelector('.fx-chip')?.classList.toggle('fx-hide', z), !!loc); const r = loc ? await rectOf(loc) : null; cue('cam', { rect: r, zoom: maxZoom }); if (r) cue('whoosh'); }
async function uncamera() { cue('cam', { rect: null }); cue('whoosh'); await page.evaluate(() => document.querySelector('.fx-chip')?.classList.remove('fx-hide')); }
async function pop(loc, icon, t, sub, opts = {}) {
  const hold = opts.hold || 2.2;
  if (loc) await loc.evaluate((n, a) => window.__fx.pop(n, ...a), [icon, t, sub, { ...opts, hold }]);
  else await fx('pop', null, icon, t, sub, { ...opts, hold });
  cue('pop');
  if (opts.zoom) { await page.evaluate(() => document.querySelector('.fx-chip')?.classList.add('fx-hide')); await sleep(60); const pb = await rectOf(page.locator('.fx-pop').last()); const tb = loc ? await rectOf(loc) : null; cue('cam', { rect: union(tb, pb), zoom: opts.zoom }); cue('whoosh'); }
  await sleep(hold * 1000 + 500); await fx('clear');
  if (opts.zoom && !opts.stay) { await sleep(150); await uncamera(); await page.evaluate(() => document.querySelector('.fx-chip')?.classList.remove('fx-hide')); }
  await sleep(400);
}
async function title(lines, sub, tags, hold) { cue('title'); await fx('title', lines, sub || null, tags || null); await sleep(hold); await fx('untitle'); await sleep(450); }
async function chapter(n, label) { await fx('chip', n, label); }
async function click(loc) {
  await loc.scrollIntoViewIfNeeded(); const b = await loc.boundingBox();
  await page.mouse.move(b.x + Math.min(b.width / 2, 150), b.y + b.height / 2, { steps: 24 }); await sleep(120);
  cue('click'); await page.mouse.down(); await sleep(70); await page.mouse.up(); await sleep(250);
}
async function scrollTo(loc, off = 300) {
  await loc.evaluate((el, off) => {
    let p = el.parentElement; while (p && !(p.scrollHeight > p.clientHeight + 10 && /auto|scroll/.test(getComputedStyle(p).overflowY))) p = p.parentElement;
    const t = p || document.scrollingElement; const r = el.getBoundingClientRect(); const pr = p ? p.getBoundingClientRect().top : 0;
    const to = t.scrollTop + (r.top - pr - off), from = t.scrollTop, t0 = performance.now();
    const step = (n) => { const k = Math.min(1, (n - t0) / 1000); const e = k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; t.scrollTop = from + (to - from) * e; if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }, off);
  await sleep(1100);
}
async function openSection(key) {
  const b = page.getByTestId(`section-${key}`); await scrollTo(b, 240);
  if ((await b.getAttribute('aria-expanded')) === 'false') await click(b); await sleep(400);
}
const settled = () => page.waitForFunction(() => !/analyzing|draft/.test(document.querySelector('[data-testid="case-status"]')?.getAttribute('data-status') || 'analyzing'), null, { timeout: 60000 });

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: W, height: H } });
  await ctx.addInitScript(FX);
  page = await ctx.newPage();
  const out = path.join(__dirname, 'frames3'); fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out);
  const cdp = await ctx.newCDPSession(page); let n = 0; const ts = [];
  cdp.on('Page.screencastFrame', (f) => { fs.writeFileSync(path.join(out, String(n++).padStart(6, '0') + '.jpg'), Buffer.from(f.data, 'base64')); ts.push(f.metadata.timestamp); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); });
  await page.goto(WEB + '/'); await page.waitForFunction(() => !!window.__fx);
  await page.mouse.move(W / 2, H + 50);
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 93, maxWidth: W, maxHeight: H });
  cue('start');

  // Hook
  await title([{ t: 'Landlord kept your deposit?' }, { t: 'Friend won\'t repay?', g: true }], 'Knowing where you stand should not be a guess.', null, 3300);
  await title([{ t: 'A chatbot gives you' }, { t: 'a confident paragraph.', strike: true }], null, null, 2500);
  await title([{ t: 'Swa.Neeti shows you' }, { t: 'the reasoning.', g: true }], null, null, 2300);

  // Hero
  const hero = page.getByRole('heading', { level: 1 }).first();
  await pop(hero, '⚖️', 'Built for <b>Indian law</b>', 'Central statutes and Supreme Court judgments', { side: 'bottom', zoom: 1.6, hold: 2.2 });

  // Intake
  await page.goto(WEB + '/cases/new'); await page.waitForFunction(() => !!window.__fx);
  await chapter('01', 'Tell your story');
  const box = page.getByLabel('Describe what happened');
  await camera(box, 1.7); await sleep(700);
  await click(box);
  await box.evaluate((n, a) => window.__fx.pop(n, ...a), ['💬', 'Just <b>tell your story</b>', 'In your own words', { side: 'top', ring: false, hold: 2.6 }]); cue('pop');
  await box.pressSequentially(INTAKE.slice(0, 110), { delay: 11 });
  await box.fill(INTAKE); await sleep(300);
  await fx('clear'); await uncamera(); await sleep(600);
  await click(page.getByRole('button', { name: /Start Analysis/i }));
  await page.waitForURL(/\/cases\/[0-9a-f-]{36}$/, { timeout: 30000 }); await page.waitForFunction(() => !!window.__fx);

  // Research
  await chapter('02', 'Research'); cue('pop');
  await fx('pop', null, '🔎', 'Searching <span class="fx-count" data-to="8313">0</span> passages', '8 central statutes · 20 Supreme Court judgments', { count: true, hold: 3 });
  await settled(); await sleep(1600); await fx('clear'); await sleep(400);

  // Assessment
  await chapter('03', 'Your assessment');
  const fav = page.getByText('In your favour', { exact: true }).first();
  if (await fav.count()) { await scrollTo(fav, 330); await pop(fav.locator('xpath=..'), '🧭', 'Arguments <b>for and against</b> you', 'Every point linked to the law it relies on', { side: 'right', zoom: 1.55, hold: 2.4 }); }

  // Clarifications
  const clar = page.getByTestId('clarifications');
  if (await clar.count()) {
    await chapter('04', 'Only what matters');
    await scrollTo(clar, 220);
    const q = clar.getByTestId('clarification').first();
    await pop(q.locator('label').first(), '❓', 'Only questions that <b>change the outcome</b>', null, { side: 'bottom', ring: false, zoom: 1.75, hold: 1.8, stay: true });
    const idk = clar.getByRole('button', { name: "I don't know" }).first();
    await click(idk);
    await pop(idk, '🤷', '<b>"I don\'t know"</b> is a fine answer', 'It stays unknown. Never treated as a fact.', { side: 'bottom', zoom: 1.75, hold: 2.4 });
  }

  // Facts with provenance
  await chapter('05', 'Traceable facts');
  await openSection('facts');
  const label = page.getByTestId('fact-row').first();
  if (await label.count()) { await scrollTo(label, 520); await pop(label, '🏷️', 'Your words stay <b>labelled as yours</b>', 'Until a document backs them up', { side: 'bottom', zoom: 1.8, hold: 2.4 }); }

  // Correction
  const input = page.getByTestId('followup-input');
  await scrollTo(input, 900); await click(input);
  await input.pressSequentially('Correction: the deposit was Rs 65,000 not Rs 60,000', { delay: 13 });
  await click(page.getByTestId('followup-send'));
  await page.getByTestId('followup-exchange').first().waitFor({ timeout: 30000 }); await sleep(500);
  await openSection('facts');
  let sup = page.getByTestId('superseded-fact').first();
  if (!(await sup.isVisible().catch(() => false))) { const t = page.getByText(/Corrected, no longer used/).first(); if (await t.count()) { await click(t); await sleep(400); } }
  if (!(await sup.isVisible().catch(() => false))) sup = page.getByText(/Corrected, no longer used/).first();
  if (await sup.count()) { await page.addStyleTag({ content: '[data-docked]{opacity:0!important;transition:opacity .4s}' }); await scrollTo(sup, 600); await pop(sup, '♻️', '<b>Nothing</b> is overwritten', 'Every correction keeps its history', { side: 'bottom', zoom: 1.7, hold: 2.4 }); }

  // Source inspector
  await chapter('06', 'Real sources');
  await openSection('statutes');
  const src = page.getByTestId('source-item').first();
  if (await src.count()) {
    await click(src); await sleep(600);
    await pop(page.getByTestId('source-exact-text'), '📜', 'The <b>exact text</b> of the law', 'One click from every claim', { side: 'left', zoom: 1.5, hold: 2.6 });
    await page.keyboard.press('Escape'); await sleep(300);
  }
  await chapter(null, null);

  // Close
  cue('title'); await fx('title', [{ t: 'Understand your case.' }, { t: 'Trace the reasoning.', g: true }], 'swa-neeti.vercel.app', ['Private', 'Source-cited', 'Built for India']); await sleep(4300);
  cue('title'); await fx('title', [{ t: 'Swa.Neeti', g: true }], 'Preliminary research support for Indian law. Not legal advice.', null); await sleep(3000);
  cue('end');
  await cdp.send('Page.stopScreencast'); await sleep(300);
  fs.writeFileSync(path.join(__dirname, 'timeline.json'), JSON.stringify({ frames: ts, cues }, null, 1));
  console.log('frames', n);
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
