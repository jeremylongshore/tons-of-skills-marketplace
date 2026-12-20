# Homepage film source

The 48-second explainer on the homepage (`public/media/homepage-tour.*`) is rendered from this
folder with [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0). Nothing here
ships in the site bundle; only the rendered files in `public/media/` do.

- `index.html` is the composition: seven scenes, GSAP timing, the site's fonts and colours.
  Every quoted line is copied word for word from the Granola pack's synthetic test notes
  (`plugins/saas-packs/granola-pack/fixtures/notes/`), and every number from its answer key.
- `narration.json` holds the spoken lines, their start times and the voice. They are spoken by
  Kokoro-82M on the machine that renders; no text leaves it.

## Rebuild

Needs Node 22.19 or later, FFmpeg, and a Python environment with `kokoro-onnx` and `soundfile`
(point `HYPERFRAMES_PYTHON` at it). Work in a scratch copy of this folder, not in the repository.

1. Copy `../../public/fonts/*.woff2` into `assets/fonts/`.
2. For each line in `narration.json`, run
   `npx hyperframes@0.10.57 tts "<text>" --voice am_michael --speed 1.05 -o assets/voice/<id>.wav`.
3. Set `DO_NOT_TRACK=1`, then run `npx hyperframes@0.10.57 check` and
   `npx hyperframes@0.10.57 render -o tour-1080.mp4`.
4. Make the web copy (about 0.9 MB, must stay under 1 MB):
   `ffmpeg -i tour-1080.mp4 -vf "scale=1280:720:flags=lanczos,fps=24" -c:v libx264 -preset slow -crf 27 -pix_fmt yuv420p -af "loudnorm=I=-17:TP=-4:LRA=11,alimiter=limit=0.6:level=false" -c:a aac -b:a 64k -ac 1 -ar 44100 -movflags +faststart homepage-tour.mp4`
5. Update `homepage-tour.en.vtt` so its cues match the narration, and the transcript in
   `src/pages/index.astro`. `scripts/homepage-proof.test.mjs` checks the size, the captions and
   the press-to-play rules.
