# Demo video

`record.js` records the walkthrough in `docs/media/swa-neeti-demo.mp4` with Playwright, against a local copy in offline demo mode.

1. Start the API with `SWANEETI_E2E_MODE=deterministic LEGAL_EMBEDDING_PROFILE=deterministic` and a fresh `SWANEETI_DATA_DIR` on port 8000, and the web app (built with `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`) on port 3000.
2. `node scripts/demo/record.js` writes a 1920x1080 WebM to `scripts/demo/raw/`.
3. Convert: `ffmpeg -ss 0.6 -i raw/<file>.webm -vf "fps=30,fade=t=in:st=0:d=0.8,format=yuv420p" -c:v libx264 -preset slow -crf 21 -movflags +faststart -an swa-neeti-demo.mp4`

## One-minute overview

`docs/media/swa-neeti-ad.mp4` is made in three steps, from `scripts/demo/` with the app running as above:

1. `node ad.js` captures 2880x1620 frames (`frames3/`) and `timeline.json` with the cue times and zoom targets.
2. `python render_ad.py` turns them into 1080p at 30 fps with eased camera zooms.
3. `python music.py` writes `score.wav`, an original ambient track with soft cue sounds timed from `timeline.json` (needs numpy). Mix: `ffmpeg -i ad3_video.mp4 -i score.wav -filter_complex "[1:a]loudnorm=I=-16:TP=-1.5[a]" -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest swa-neeti-ad.mp4`
