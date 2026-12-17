# Demo video

`record.js` records the walkthrough in `docs/media/swa-neeti-demo.mp4` with Playwright, against a local copy in offline demo mode.

1. Start the API with `SWANEETI_E2E_MODE=deterministic LEGAL_EMBEDDING_PROFILE=deterministic` and a fresh `SWANEETI_DATA_DIR` on port 8000, and the web app (built with `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`) on port 3000.
2. `node scripts/demo/record.js` writes a 1920x1080 WebM to `scripts/demo/raw/`.
3. Convert: `ffmpeg -ss 0.6 -i raw/<file>.webm -vf "fps=30,fade=t=in:st=0:d=0.8,format=yuv420p" -c:v libx264 -preset slow -crf 21 -movflags +faststart -an swa-neeti-demo.mp4`

`ad.js` records the 60-second overview (`docs/media/swa-neeti-ad.mp4`) the same way, with kinetic titles and pop-up callouts; it writes to `scripts/demo/raw-ad/`.
