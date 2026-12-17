// Short ad-style cut of Swa.Neeti with animated pop-up callouts, kinetic titles and camera zooms.
// Runs against a local copy in offline demo mode (see scripts/demo/README.md).
const { chromium } = require('playwright');
const path = require('path');

const WEB = process.env.WEB || 'http://localhost:3000';
const W = 1920, H = 1080;
const INTAKE = 'I paid a security deposit of Rs 60,000 by bank transfer to my landlord in Pune under a written agreement that it would be returned within one month of vacating. I vacated on 31 January 2026 and he returned only Rs 27,000, deducting for repainting and a power bill I say I already paid.';

const FX = `
(() => { const init = () => {
  if (window.__fx) return;
  const css = document.createElement('style');
  css.textContent = \`
  .fx-layer{position:fixed;inset:0;z-index:2147483640;pointer-events:none;font-family:var(--font-geist),system-ui,sans-serif}
  .fx-title{position:fixed;inset:0;z-index:2147483644;background:radial-gradient(ellipse at 50% 40%,#10201b 0%,#07110F 70%);display:flex;
    flex-direction:column;align-items:center;justify-content:center;text-align:center;opacity:0;transition:opacity .35s ease}
  .fx-title.on{opacity:1}
  .fx-title .l{font:600 104px/1.08 var(--font-crimson),Georgia,serif;color:#F3EFE6;letter-spacing:-.01em}
  .fx-title .l.g{color:#DAC187}
  .fx-title .s{margin-top:26px;font:500 34px var(--font-geist),sans-serif;color:#C8C0B0}
  .fx-title .tag{margin-top:34px;display:flex;gap:16px}
  .fx-title .tag span{border:1px solid #C5A15B;color:#DAC187;border-radius:999px;padding:10px 22px;font:600 24px var(--font-geist),sans-serif}
  .fx-w{display:inline-block;opacity:0;transform:translateY(46px) scale(.96);filter:blur(6px);animation:fxw .55s cubic-bezier(.2,.9,.25,1.2) forwards}
  @keyframes fxw{to{opacity:1;transform:none;filter:none}}
  .fx-strike{position:relative}
  .fx-strike:after{content:'';position:absolute;left:-2%;top:54%;height:7px;width:0;background:#E08A7A;border-radius:4px;animation:fxs .45s .9s ease forwards}
  @keyframes fxs{to{width:104%}}
  .fx-pop{position:fixed;z-index:2147483643;display:flex;align-items:center;gap:14px;background:#C5A15B;color:#07110F;border-radius:18px;
    padding:16px 26px;font:700 30px/1.2 var(--font-geist),sans-serif;box-shadow:0 22px 60px rgba(0,0,0,.55),0 0 0 6px rgba(197,161,91,.18);
    transform:scale(0) rotate(-4deg);opacity:0;animation:fxpop .6s cubic-bezier(.18,1.4,.4,1) forwards, fxfloat 2.6s .6s ease-in-out infinite;white-space:nowrap}
  .fx-pop.dark{background:#0E1815;color:#F3EFE6;border:2px solid #C5A15B}
  .fx-pop.red{background:#E08A7A}
  .fx-pop .e{font-size:36px}
  .fx-pop small{display:block;font:500 21px var(--font-geist),sans-serif;opacity:.8;margin-top:4px;white-space:normal;max-width:520px}
  .fx-pop.out{animation:fxout .35s ease forwards}
  @keyframes fxpop{0%{opacity:0;transform:scale(0) rotate(-6deg)}100%{opacity:1;transform:scale(1) rotate(0)}}
  @keyframes fxfloat{0%,100%{translate:0 0}50%{translate:0 -6px}}
  @keyframes fxout{to{opacity:0;transform:scale(.6) translateY(10px)}}
  .fx-ring{position:fixed;z-index:2147483642;border:4px solid #DAC187;border-radius:14px;box-shadow:0 0 0 9999px rgba(7,17,15,.42),0 0 30px rgba(218,193,135,.6);
    opacity:0;transform:scale(1.15);animation:fxring .45s ease forwards}
  .fx-ring:after{content:'';position:absolute;inset:-4px;border:4px solid #DAC187;border-radius:14px;animation:fxpulse 1.4s .4s ease-out infinite}
  .fx-ring.out{animation:fxout .3s ease forwards}
  @keyframes fxring{to{opacity:1;transform:none}}
  @keyframes fxpulse{0%{opacity:.8;transform:scale(1)}100%{opacity:0;transform:scale(1.12)}}
  .fx-line{position:fixed;z-index:2147483642;height:3px;background:#DAC187;transform-origin:0 50%;transform:scaleX(0);animation:fxline .4s .15s ease forwards;border-radius:3px}
  .fx-line.out{animation:fxout .3s ease forwards}
  @keyframes fxline{to{transform:scaleX(1)}}
  .fx-dot{position:fixed;z-index:2147483642;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;background:#DAC187;box-shadow:0 0 0 6px rgba(218,193,135,.3)}
  .fx-count{font-variant-numeric:tabular-nums}
  .fx-bar{position:fixed;left:0;top:0;height:6px;background:linear-gradient(90deg,#B78D43,#DAC187);z-index:2147483645;width:0;transition:width .3s linear}
  #fx-cursor{position:fixed;z-index:2147483647;width:24px;height:24px;margin:-12px 0 0 -12px;border-radius:50%;background:rgba(218,193,135,.45);
    border:2px solid #F3EFE6;pointer-events:none;left:-60px;top:-60px;transition:transform .12s}
  #fx-cursor.d{transform:scale(.65)}
  body{transition:transform .9s cubic-bezier(.4,.0,.2,1)}
  \`;
  document.documentElement.appendChild(css);
  const layer = document.createElement('div'); layer.className = 'fx-layer'; document.documentElement.appendChild(layer);
  const cur = document.createElement('div'); cur.id = 'fx-cursor'; document.documentElement.appendChild(cur);
  addEventListener('mousemove', e => { cur.style.left = e.clientX + 'px'; cur.style.top = e.clientY + 'px'; }, true);
  addEventListener('mousedown', () => cur.classList.add('d'), true);
  addEventListener('mouseup', () => cur.classList.remove('d'), true);
  const words = (t, d0, cls) => t.split(' ').map((w, i) => '<span class="fx-w ' + (cls||'') + '" style="animation-delay:' + (d0 + i * 0.09).toFixed(2) + 's">' + w + '</span>').join(' ');
  window.__fx = {
    title(lines, sub, tags) {
      layer.querySelectorAll('.fx-title').forEach(n => n.remove());
      const t = document.createElement('div'); t.className = 'fx-title';
      let d = 0.1, html = '';
      for (const l of lines) { const cls = l.g ? 'l g' : 'l'; html += '<div class="' + cls + '">' + (l.strike ? '<span class="fx-strike">' + words(l.t, d) + '</span>' : words(l.t, d)) + '</div>'; d += l.t.split(' ').length * 0.09 + 0.25; }
      if (sub) html += '<div class="s">' + words(sub, d + 0.1) + '</div>';
      if (tags) html += '<div class="tag">' + tags.map((x, i) => '<span class="fx-w" style="animation-delay:' + (d + 0.5 + i * 0.15) + 's">' + x + '</span>').join('') + '</div>';
      t.innerHTML = html; layer.appendChild(t); requestAnimationFrame(() => t.classList.add('on'));
    },
    untitle() { layer.querySelectorAll('.fx-title').forEach(n => { n.classList.remove('on'); setTimeout(() => n.remove(), 400); }); },
    pop(rect, html, opts) {
      opts = opts || {};
      const g = document.createElement('div'); g.className = 'fx-g';
      const pad = 8;
      if (opts.ring !== false && rect) {
        const r = document.createElement('div'); r.className = 'fx-ring';
        Object.assign(r.style, { left: rect.x - pad + 'px', top: rect.y - pad + 'px', width: rect.w + pad * 2 + 'px', height: rect.h + pad * 2 + 'px' });
        if (opts.noshade) r.style.boxShadow = '0 0 30px rgba(218,193,135,.6)';
        g.appendChild(r);
      }
      const p = document.createElement('div'); p.className = 'fx-pop ' + (opts.style || ''); p.innerHTML = html; g.appendChild(p);
      layer.appendChild(g);
      const pw = p.offsetWidth, ph = p.offsetHeight;
      let px, py, ax, ay;
      const side = opts.side || (rect && rect.x + rect.w + pw + 120 < innerWidth ? 'right' : (rect && rect.x - pw - 120 > 0 ? 'left' : 'top'));
      if (!rect) { px = (innerWidth - pw) / 2; py = innerHeight * 0.72; }
      else if (side === 'right') { ax = rect.x + rect.w + pad; ay = rect.y + Math.min(rect.h / 2, 60); px = ax + 90; py = ay - ph / 2; }
      else if (side === 'left') { ax = rect.x - pad; ay = rect.y + Math.min(rect.h / 2, 60); px = ax - 90 - pw; py = ay - ph / 2; }
      else if (side === 'bottom') { ax = rect.x + rect.w / 2; ay = rect.y + rect.h + pad; px = ax - pw / 2; py = ay + 70; }
      else { ax = rect.x + rect.w / 2; ay = rect.y - pad; px = ax - pw / 2; py = ay - 70 - ph; }
      px = Math.max(30, Math.min(innerWidth - pw - 30, px)); py = Math.max(30, Math.min(innerHeight - ph - 30, py));
      p.style.left = px + 'px'; p.style.top = py + 'px'; p.style.transformOrigin = side === 'right' ? '0 50%' : side === 'left' ? '100% 50%' : '50% 100%';
      if (rect && opts.line !== false) {
        const bx = side === 'right' ? px : side === 'left' ? px + pw : px + pw / 2;
        const by = side === 'right' || side === 'left' ? py + ph / 2 : side === 'bottom' ? py : py + ph;
        const len = Math.hypot(bx - ax, by - ay), ang = Math.atan2(by - ay, bx - ax);
        const ln = document.createElement('div'); ln.className = 'fx-line';
        Object.assign(ln.style, { left: ax + 'px', top: ay + 'px', width: len + 'px', rotate: ang + 'rad' }); g.appendChild(ln);
        const dot = document.createElement('div'); dot.className = 'fx-dot'; Object.assign(dot.style, { left: ax + 'px', top: ay + 'px' }); g.appendChild(dot);
      }
      if (opts.count) { const el = p.querySelector('.fx-count'); const end = +el.dataset.to; const t0 = performance.now();
        const tick = n => { const k = Math.min(1, (n - t0) / 1200); el.textContent = Math.round(end * (1 - Math.pow(1 - k, 3))).toLocaleString('en-IN'); if (k < 1) requestAnimationFrame(tick); }; requestAnimationFrame(tick); }
      return true;
    },
    clear() { layer.querySelectorAll('.fx-g').forEach(g => { g.querySelectorAll('.fx-pop,.fx-ring,.fx-line,.fx-dot').forEach(n => n.classList.add('out')); setTimeout(() => g.remove(), 380); }); },
    zoom(rect, s) {
      const b = document.body;
      if (!rect || s === 1) { b.style.transform = ''; return; }
      b.style.transformOrigin = (rect.x + rect.w / 2) + 'px ' + (rect.y + rect.h / 2 + (document.scrollingElement.scrollTop || 0)) + 'px';
      b.style.transform = 'scale(' + s + ')';
    },
    bar(p) { let b = document.querySelector('.fx-bar'); if (!b) { b = document.createElement('div'); b.className = 'fx-bar'; document.documentElement.appendChild(b); } b.style.width = (p * 100) + '%'; },
  };
}; if (document.documentElement && document.body) init(); else document.addEventListener('DOMContentLoaded', init); })();`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let page;
const fx = async (fn, ...args) => { await page.waitForFunction(() => !!window.__fx); return page.evaluate(([fn, args]) => window.__fx[fn](...args), [fn, args]); };
async function rectOf(loc) { const b = await loc.boundingBox(); return b && { x: b.x, y: b.y, w: b.width, h: b.height }; }
async function pop(loc, html, opts = {}, hold = 2200) {
  const r = loc ? await rectOf(loc) : null;
  await fx('pop', r, html, opts); await sleep(hold); await fx('clear'); await sleep(350);
}
async function title(lines, sub, tags, hold) { await fx('title', lines, sub || null, tags || null); await sleep(hold); await fx('untitle'); await sleep(380); }
async function click(loc) {
  await loc.scrollIntoViewIfNeeded(); const b = await loc.boundingBox();
  await page.mouse.move(b.x + Math.min(b.width / 2, 100), b.y + b.height / 2, { steps: 18 }); await sleep(120);
  await page.mouse.down(); await sleep(70); await page.mouse.up(); await sleep(250);
}
async function scrollTo(loc, off = 160) {
  await loc.evaluate((el, off) => {
    let p = el.parentElement; while (p && !(p.scrollHeight > p.clientHeight + 10 && /auto|scroll/.test(getComputedStyle(p).overflowY))) p = p.parentElement;
    const t = p || document.scrollingElement; const r = el.getBoundingClientRect(); const pr = p ? p.getBoundingClientRect().top : 0;
    t.scrollTo({ top: t.scrollTop + r.top - pr - off, behavior: 'smooth' });
  }, off);
  await sleep(900);
}
async function openSection(key) {
  const b = page.getByTestId(`section-${key}`); await scrollTo(b, 120);
  if ((await b.getAttribute('aria-expanded')) === 'false') await click(b); await sleep(500);
}
const settled = () => page.waitForFunction(() => !/analyzing|draft/.test(document.querySelector('[data-testid="case-status"]')?.getAttribute('data-status') || 'analyzing'), null, { timeout: 60000 });

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: path.join(__dirname, 'raw-ad'), size: { width: W, height: H } } });
  await ctx.addInitScript(FX);
  page = await ctx.newPage();
  await page.goto(WEB + '/'); await sleep(300);

  // Hook
  await title([{ t: 'Landlord kept your deposit?' }, { t: 'Friend won\'t repay?', g: true }], 'Knowing where you stand under Indian law should not be a guess.', null, 3600);
  await title([{ t: 'A chatbot gives you', }, { t: 'a confident paragraph.', strike: true }], null, null, 2600);
  await title([{ t: 'Swa.Neeti shows you' }, { t: 'the reasoning.', g: true }], null, null, 2400);

  // Hero
  await sleep(600);
  const hero = page.getByRole('heading', { level: 1 }).first();
  await pop(hero, '<span class="e">⚖️</span><div>Built for Indian law<small>Central statutes and Supreme Court judgments</small></div>', { side: 'bottom' }, 2600);

  // Intake
  await page.goto(WEB + '/cases/new'); await sleep(500);
  const box = page.getByLabel('Describe what happened');
  await fx('zoom', await rectOf(box), 1.18); await sleep(500);
  await click(box);
  await fx('pop', await rectOf(box), '<span class="e">💬</span><div>Just tell your story</div>', { side: 'top', ring: false });
  await box.pressSequentially(INTAKE.slice(0, 120), { delay: 9 });
  await box.fill(INTAKE); await sleep(400);
  await fx('clear'); await fx('zoom', null, 1); await sleep(700);
  await click(page.getByRole('button', { name: /Start Analysis/i }));
  await page.waitForURL(/\/cases\/[0-9a-f-]{36}$/, { timeout: 30000 });

  // Research
  await fx('pop', null, '<span class="e">🔎</span><div>Searching <span class="fx-count" data-to="8313">0</span> passages<small>8 central statutes · 20 Supreme Court judgments</small></div>', { count: true });
  await settled(); await sleep(1400); await fx('clear'); await sleep(400);

  // Assessment
  const assess = page.getByText('Legal analysis', { exact: true }).first();
  if (await assess.count()) { await scrollTo(assess, 120); await pop(assess, '<span class="e">🧭</span><div>Arguments for <u>and</u> against you<small>Every point linked to the law it relies on</small></div>', { side: 'right' }, 2600); }

  // Clarifications
  const clar = page.getByTestId('clarifications');
  if (await clar.count()) {
    await scrollTo(clar, 140);
    await pop(clar.locator('label').first(), '<span class="e">❓</span><div>Only questions that change the outcome</div>', { side: 'right' }, 2000);
    const idk = clar.getByRole('button', { name: "I don't know" }).first();
    await click(idk);
    await pop(idk, '<span class="e">🤷</span><div>"I don\'t know" is fine<small>It stays unknown. Never treated as a fact.</small></div>', { side: 'right', style: 'dark' }, 2400);
  }

  // Facts with provenance
  await openSection('facts');
  const label = page.getByText('From your description').first();
  if (await label.count()) await pop(label, '<span class="e">🏷️</span><div>Your words stay labelled as yours<small>Until a document backs them up</small></div>', { side: 'right' }, 2600);

  // Correction
  const input = page.getByTestId('followup-input');
  await scrollTo(input, 520); await click(input);
  await input.pressSequentially('Correction: the deposit was Rs 65,000 not Rs 60,000', { delay: 12 });
  await click(page.getByTestId('followup-send'));
  await page.getByTestId('followup-exchange').first().waitFor({ timeout: 30000 }); await sleep(600);
  const sup = page.getByTestId('superseded-fact').first();
  if (await sup.count()) { await scrollTo(sup, 300); await pop(sup, '<span class="e">♻️</span><div>Nothing is overwritten<small>Corrections keep a full history</small></div>', { side: 'right' }, 2400); }

  // Source inspector
  await openSection('statutes');
  const src = page.getByTestId('source-item').first();
  if (await src.count()) {
    await click(src); await sleep(500);
    const insp = page.getByTestId('source-exact-text');
    await pop(insp, '<span class="e">📜</span><div>The exact text of the law<small>One click from every claim</small></div>', { side: 'left' }, 2800);
    await page.keyboard.press('Escape'); await sleep(300);
  }

  // Close
  await title([{ t: 'Understand your case.' }, { t: 'Trace the reasoning.', g: true }], 'swa-neeti.vercel.app', ['Private', 'Source-cited', 'Built for India'], 4200);
  await fx('title', [{ t: 'Swa.Neeti' }], 'Preliminary research support for Indian law. Not legal advice.', null); await sleep(2600);

  await ctx.close(); await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
