# Voice and timing

Kokoro 0.9.4 uses the Duove reference voice `af_heart` at 1.05×. Run `npm run voice` from the parent folder with uv, FFmpeg and curl installed. The first build needs access to the Kokoro model and voice. The audio is generated locally.

Keep the first number on each script line aligned with the original capture clock. Vertical bars separate caption phrases. The build uses the synthesized words to set the new timeline, with short breaths and slightly longer holds for the map and reroute. It keeps seven seconds for credits. Run `python3 voice/verify.py` from the parent folder to check the audio and captions.
