# ProVision narration

The spoken walkthrough uses Kokoro 0.9.4 with the American English male voice `am_michael` at 1.03× speed. The build runs locally on CPU. FFmpeg normalizes each chapter to a target of −16 LUFS with a −1.5 dBTP ceiling. Output audio is mono PCM, 24 kHz, 16 bit.

## Rebuild

Run these commands from `demo-video` with `uv`, `curl`, `ffmpeg`, and Python available.

```sh
uv run --python 3.12 voice/build.py
python3 voice/verify.py
```

The first run needs internet access for Python packages, the English language model, the [Kokoro model and Michael voice](https://huggingface.co/hexgrad/Kokoro-82M). The voice file is checked against its SHA-256 digest before loading. Subsequent builds reuse local weights and a per-line synthesis cache. The WAVs, model weights, and cache are generated files.

## Editing the delivery

In `script.txt`, a heading gives the chapter number, desired duration in seconds, and title. Each line begins with a target start time in seconds relative to its chapter. A vertical bar marks a caption break within a spoken line. The build adjusts start times when narration needs more room. It reserves nine seconds of music after the final line for credits. If a chapter grows, use the new timestamps when rendering the video.

The `phones` dictionary in `build.py` controls pronunciation. The `present` function changes spoken numbers and abbreviations to their on-screen spellings. The first “ProVision” occurs at 00:11.705 in this build. Listen there to review the requested “Pro-Vision” pronunciation.

## Outputs

- `01.wav` through `15.wav` contain narration and planned pauses.
- Each matching JSON file gives local word and phrase times in seconds, derived directly from Kokoro's token timings.
- `voiceover.wav` joins the chapters without gaps.
- `scenes.json` provides each chapter's absolute start and duration. Add its start to the local word or caption time to find the absolute time.
- `captions.srt` uses absolute timecodes. `transcript.md` contains the readable chapter transcript.

The verification script checks PCM format, duration, every chapter boundary, caption order and alignment, subtitle text, and the exact audio concatenation. It does not evaluate how a pronunciation sounds.
