// Records a captioned walkthrough of Swa.Neeti running locally in deterministic demo mode.
const { chromium } = require('playwright');
const path = require('path');

const WEB = 'http://localhost:3000';
const W = 1920, H = 1080;
const INTAKE = 'I paid a security deposit of Rs 60,000 by bank transfer to my landlord in Pune under a written agreement that it would be returned within one month of vacating. I vacated on 31 January 2026 and he returned only Rs 27,000, deducting for repainting and a power bill I say I already paid.';

const OVERLAY = `
(() => { const init = () => {
  if (window.__snReady) return; window.__snReady = true;
  const style = document.createElement('style');
  style.textContent = \`
    #sn-cursor{position:fixed;z-index:2147483647;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;
      background:rgba(197,161,91,.35);border:2px solid #DAC187;pointer-events:none;transition:transform .12s ease;left:-50px;top:-50px}
    #sn-cursor.down{transform:scale(.7);background:rgba(197,161,91,.7)}
    #sn-cap{position:fixed;z-index:2147483646;left:50%;bottom:44px;transform:translateX(-50%);max-width:1340px;
      background:rgba(7,17,15,.92);border:1px solid #244D40;border-left:4px solid #C5A15B;border-radius:12px;
      padding:18px 28px;color:#F3EFE6;font:500 27px/1.4 var(--font-geist),system-ui,sans-serif;
      box-shadow:0 18px 50px rgba(0,0,0,.45);opacity:0;transition:opacity .45s ease;pointer-events:none}
    #sn-cap.on{opacity:1}
    #sn-cap b{color:#DAC187;font-weight:600}
    #sn-card{position:fixed;inset:0;z-index:2147483645;background:radial-gradient(ellipse at 30% 20%,#0E1815 0%,#07110F 65%);
      color:#F3EFE6;display:flex;flex-direction:column;justify-content:center;padding:0 170px;opacity:0;transition:opacity .6s ease;pointer-events:none}
    #sn-card.on{opacity:1}
    #sn-card .k{font:600 22px var(--font-geist),sans-serif;letter-spacing:.18em;text-transform:uppercase;color:#C5A15B;margin-bottom:22px}
    #sn-card h1{font:600 88px/1.05 var(--font-crimson),Georgia,serif;margin:0 0 26px}
    #sn-card h2{font:600 64px/1.1 var(--font-crimson),Georgia,serif;margin:0 0 34px}
    #sn-card p{font:400 30px/1.5 var(--font-geist),sans-serif;color:#C8C0B0;max-width:1300px;margin:0 0 14px}
    #sn-card .flow{display:flex;flex-wrap:wrap;gap:14px;align-items:center;margin:10px 0 30px}
    #sn-card .step{border:1px solid #244D40;background:#0E1815;border-radius:10px;padding:14px 20px;font:500 25px var(--font-geist),sans-serif}
    #sn-card .step.v{border-color:#7B9E87;color:#cfe3d5}
    #sn-card .arr{color:#C5A15B;font-size:28px}
    #sn-card .grid{display:grid;grid-template-columns:1fr 1fr;gap:20px 40px;margin-top:6px}
    #sn-card .cell{border-left:3px solid #C5A15B;padding:6px 0 6px 20px}
    #sn-card .cell b{display:block;font:600 30px var(--font-geist),sans-serif;color:#F3EFE6;margin-bottom:6px}
    #sn-card .cell span{font:400 24px/1.45 var(--font-geist),sans-serif;color:#C8C0B0}
    #sn-card .small{font-size:22px;color:#979184;margin-top:26px}
  \`;
  document.documentElement.appendChild(style);
  const c = document.createElement('div'); c.id = 'sn-cursor';
  const cap = document.createElement('div'); cap.id = 'sn-cap';
  const card = document.createElement('div'); card.id = 'sn-card';
  document.body.append(card, cap, c);
  addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
  addEventListener('mousedown', () => c.classList.add('down'), true);
  addEventListener('mouseup', () => c.classList.remove('down'), true);
  window.__snCap = (html) => { if (!html) { cap.classList.remove('on'); return; } cap.innerHTML = html; cap.classList.add('on'); };
  window.__snCard = (html) => { if (!html) { card.classList.remove('on'); return; } card.innerHTML = html; card.classList.add('on'); };
  }; if (document.body) init(); else document.addEventListener('DOMContentLoaded', init); })();`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let page, mouse = { x: W / 2, y: H / 2 };

async function ready() { await page.waitForFunction(() => !!window.__snCap); }
async function cap(html, hold = 0) { await ready(); await page.evaluate((h) => window.__snCap(h), html); if (hold) await sleep(hold); }
async function card(html, hold) {
  await ready(); await cap(null);
  await page.evaluate((h) => window.__snCard(h), html); await sleep(hold);
  await page.evaluate(() => window.__snCard(null)); await sleep(700);
}
async function moveTo(locator) {
  await locator.scrollIntoViewIfNeeded();
  const b = await locator.boundingBox();
  const x = b.x + Math.min(b.width / 2, 120), y = b.y + b.height / 2;
  await page.mouse.move(x, y, { steps: 28 }); mouse = { x, y }; await sleep(250);
}
async function click(locator) { await moveTo(locator); await page.mouse.down(); await sleep(90); await page.mouse.up(); await sleep(500); }
async function smoothScroll(px, ms = 2200) {
  await page.evaluate(([px, ms]) => new Promise((res) => {
    const el = document.scrollingElement; const main = document.querySelector('main');
    const t = (main && main.scrollHeight > main.clientHeight + 10 && getComputedStyle(main).overflowY !== 'visible') ? main : el;
    const start = t.scrollTop, t0 = performance.now();
    const step = (now) => { const k = Math.min(1, (now - t0) / ms); const e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      t.scrollTop = start + px * e; if (k < 1) requestAnimationFrame(step); else res(); };
    requestAnimationFrame(step);
  }), [px, ms]);
}
async function scrollToEl(locator, offset = 160) {
  await page.evaluate(([sel, off]) => {}, ['', offset]);
  await locator.evaluate((el, off) => {
    let p = el.parentElement; while (p && !(p.scrollHeight > p.clientHeight + 10 && /auto|scroll/.test(getComputedStyle(p).overflowY))) p = p.parentElement;
    const t = p || document.scrollingElement; const r = el.getBoundingClientRect(); const pr = p ? p.getBoundingClientRect().top : 0;
    t.scrollTo({ top: t.scrollTop + r.top - pr - off, behavior: 'smooth' });
  }, offset);
  await sleep(1300);
}
async function openSection(key) {
  const b = page.getByTestId(`section-${key}`);
  await scrollToEl(b, 140);
  if ((await b.getAttribute('aria-expanded')) === 'false') await click(b);
  await sleep(700);
}
async function send(text, hold = 4500) {
  const input = page.getByTestId('followup-input');
  await scrollToEl(input, 420);
  await click(input);
  await input.pressSequentially(text, { delay: 28 });
  const before = await page.getByTestId('followup-exchange').count();
  await click(page.getByTestId('followup-send'));
  await page.waitForFunction((n) => document.querySelectorAll('[data-testid="followup-exchange"]').length > n, before, { timeout: 30000 });
  const last = page.getByTestId('followup-exchange').last();
  await scrollToEl(last, 200);
  await sleep(hold);
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: path.join(__dirname, 'raw'), size: { width: W, height: H } } });
  await ctx.addInitScript(OVERLAY);
  page = await ctx.newPage();

  // 1. Intro
  await page.goto(WEB + '/'); await sleep(600);
  await card(`<div class="k">Swa.Neeti</div><h1>Understand your case.<br>Trace the reasoning.</h1>
    <p>A provenance-first legal research workspace for Indian civil disputes.</p>
    <p class="small">Demo recorded on a local copy in offline demo mode, with a scripted model and invented facts. Not legal advice.</p>`, 6500);

  // 2. Landing page
  await cap('You describe what happened in plain words. Swa.Neeti separates <b>what you said</b>, <b>what your documents show</b> and <b>what the law says</b>.', 5500);
  await smoothScroll(900, 3500); await sleep(2500);
  await smoothScroll(900, 3500); await sleep(2500);
  await cap(null);

  // 3. How it works
  await card(`<div class="k">How it works</div><h2>LLMs propose. Deterministic services validate.</h2>
    <div class="flow"><span class="step">Intake</span><span class="arr">→</span><span class="step">Clarifying questions</span><span class="arr">→</span>
    <span class="step">Issue &amp; research plan</span><span class="arr">→</span><span class="step v">Hybrid retrieval</span><span class="arr">→</span>
    <span class="step">Arguments for &amp; against</span><span class="arr">→</span><span class="step v">Reasoning graph + validation</span><span class="arr">→</span><span class="step">Preliminary assessment</span></div>
    <p>Models draft facts, issues and arguments. Code checks every citation against a curated corpus of 8 central statutes and 20 Supreme Court judgments, and anything unsupported is dropped or flagged as a gap.</p>`, 11000);

  // 4. New case
  await page.goto(WEB + '/cases/new'); await sleep(900);
  await cap('Start a case by writing it the way you would tell a friend.', 2500);
  const box = page.getByLabel('Describe what happened');
  await click(box);
  await box.pressSequentially(INTAKE, { delay: 14 });
  await sleep(800);
  await cap('Press <b>Start analysis</b>. The run happens in the background and survives a page refresh.', 1500);
  await click(page.getByRole('button', { name: /Start Analysis/i }));
  await page.waitForURL(/\/cases\/[0-9a-f-]{36}$/, { timeout: 30000 });
  await sleep(1500);
  await cap('Live progress shows each stage: intake, issues, research, arguments, validation and synthesis.', 0);
  await page.getByTestId('case-status').waitFor();
  await page.waitForFunction(() => !/analyzing|draft/.test(document.querySelector('[data-testid="case-status"]')?.getAttribute('data-status') || 'analyzing'), null, { timeout: 60000 });
  await sleep(2500);

  // 5. Assessment
  await cap('The <b>preliminary assessment</b>: issues, arguments on both sides, and the research gaps stated plainly.', 4500);
  await smoothScroll(700, 3000); await sleep(3000);
  await smoothScroll(700, 3000); await sleep(3000);

  // 6. Clarifications
  const clar = page.getByTestId('clarifications');
  if (await clar.count()) {
    await scrollToEl(clar, 120);
    await cap('It asks only questions that could change the analysis. <b>"I don\'t know"</b> is a valid answer and is never treated as a fact.', 3000);
    const inputs = clar.locator('input');
    await click(inputs.nth(0)); await inputs.nth(0).pressSequentially('Pune, Maharashtra', { delay: 45 });
    await sleep(600);
    await click(clar.getByRole('button', { name: "I don't know" }).nth(1));
    await sleep(800);
    await click(page.getByTestId('clarify-submit'));
    await sleep(3000);
  }

  // 7. Facts
  await openSection('facts');
  await cap('Every fact is labelled with where it came from: <b>your statement</b>, a clarification, or a document.', 5000);
  await smoothScroll(400, 2000); await sleep(1500);

  // 8. Conversation
  await cap('Ask about the case in plain language. Answers cite the sources they rely on.', 0);
  await send('Which provisions of the Contract Act are relevant to the deposit?', 4000);
  await cap('Correct a fact. The old version is kept in a <b>correction history</b>, and the analysis is marked as out of date.', 0);
  await send('Correction: the deposit was Rs 65,000 not Rs 60,000', 5000);
  await cap('Ask <b>"what if"</b> to explore a scenario without changing the case record.', 0);
  await send('What if the landlord says I damaged the walls?', 4000);

  // 9. Sources
  await openSection('statutes');
  await cap('Open any source to see the <b>exact stored text</b> of the statute or judgment, with its version.', 1500);
  const src = page.getByTestId('source-item').first();
  if (await src.count()) { await click(src); await sleep(5500); await page.keyboard.press('Escape'); await sleep(800); }

  // 10. Evidence
  await openSection('evidence');
  await cap('Upload evidence: PDFs with selectable text, TXT or Markdown. Passages are linked to your facts.', 1500);
  await page.getByTestId('evidence-upload').setInputFiles(path.join(__dirname, 'agreement.txt'));
  await sleep(2500);
  const doc = page.getByText('agreement.txt').first();
  if (await doc.count()) { await scrollToEl(doc, 260); await moveTo(doc); }
  await sleep(4000);

  // 11. Re-run
  const rerun = page.getByTestId('rerun-analysis');
  await scrollToEl(rerun, 300);
  await cap('<b>Re-run analysis</b> to use the corrections and new evidence. Earlier results stay until the new run finishes.', 1200);
  await click(rerun);
  await page.waitForFunction(() => !/analyzing|draft/.test(document.querySelector('[data-testid="case-status"]')?.getAttribute('data-status') || 'analyzing'), null, { timeout: 60000 });
  await sleep(3500);
  await cap(null);

  // 12. Library
  await page.goto(WEB + '/cases'); await sleep(800);
  await cap('Cases are saved privately. The library shows each one with a truthful status.', 4500);
  await cap(null);

  // 13. Architecture
  await card(`<div class="k">Online, on free plans</div><h2>How it runs at swa-neeti.vercel.app</h2>
    <div class="grid">
      <div class="cell"><b>Vercel</b><span>Next.js 15 web app with React 19</span></div>
      <div class="cell"><b>Render</b><span>FastAPI service and background research jobs</span></div>
      <div class="cell"><b>Supabase</b><span>Google sign-in, PostgreSQL case database, private document storage</span></div>
      <div class="cell"><b>Cloudflare Workers AI</b><span>GLM 4.7 Flash with GPT-OSS 120B and Gemma fallbacks, BGE-M3 search vectors</span></div>
    </div>
    <p class="small">Each case is an append-only log of assertions with a run ledger, so every result can be traced to the facts and sources it used.</p>`, 11000);

  // 14. Future
  await card(`<div class="k">What comes next</div><h2>How we intend to improve it</h2>
    <div class="grid">
      <div class="cell"><b>Wider legal coverage</b><span>State rent-control and tenancy laws, High Court judgments, more central Acts</span></div>
      <div class="cell"><b>Scanned documents</b><span>OCR for image PDFs and photos of agreements and receipts</span></div>
      <div class="cell"><b>Export and sharing</b><span>Download the assessment as PDF or Word to take to a lawyer</span></div>
      <div class="cell"><b>Visual reasoning map</b><span>An interactive graph from each fact to the law it touches</span></div>
      <div class="cell"><b>Collaboration</b><span>Share a case with a lawyer or family member, and search across your cases</span></div>
      <div class="cell"><b>Measured quality</b><span>A larger benchmark of real dispute patterns to track retrieval and reasoning</span></div>
    </div>`, 13000);

  // 15. Outro
  await card(`<div class="k">Swa.Neeti</div><h1>swa-neeti.vercel.app</h1>
    <p>Preliminary research support for Indian law. Not legal advice.</p>
    <p class="small">github.com/vaishnavg121/swa-neeti</p>`, 6000);

  await ctx.close(); await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
