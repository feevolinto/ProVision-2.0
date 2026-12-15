# ProVision 2.0 · CMSC 122 · 30 fps

[Play the demonstration](out/ProVision-2.0.mp4) · [Subtitle file](out/ProVision-2.0.srt) · [Transcript](voice/transcript.md) · [Chapter guide](docs/timeline.md)

The MP4 includes English captions and 15 chapter markers. Submit the MP4 through the designated group member. The SRT is a separate accessibility and editing resource. Enabling it on top of the burned-in captions will show duplicates.

The walkthrough follows a 20-ton delivery from Davao to Butuan, changes the truck and supplier, tests a fee increase and plans a separate delivery through Valencia Depot. The routing weights model full-payload cost per ton. The final bill counts actual trips and crew days. Distances and rates are examples. [Verification and scope](docs/verification.md) documents the calculations, course mapping and outstanding items. [Defense notes](docs/defense.md) cover the implementation and likely questions.

## Edit and reproduce

Keep this directory immediately inside the ProVision repository. The editable production archive includes the recorded clips and synthesized narration. Extract it at the project root. The source files also work directly in this workspace. Use Linux, Node 22, g++, the project Python environment with NumPy and Pillow, FFmpeg with libass and libx264, and IBM Plex Sans and Maple Mono for matching typography.

From this directory, reuse the captured footage and generated voice with the following commands.

```sh
npm ci
mkdir -p out
npm run cards
npm run music
npm run render
npm run check
```

* [Recording](capture/README.md) covers Playwright and the local virtual display. Use `npm run capture` only to replace the existing takes. Browser interactions are automated. The displayed cursor tracks the actual mouse events. The Streamlit source and data remain unchanged.
* [Voice](voice/README.md) covers the local male Kokoro narration. Edit `voice/script.txt` and run `npm run voice` before recording changed scenes. Check “ProVision” at 00:09.105 and listen to the place names before submitting.
* Remotion reads the graph, Dijkstra, Kruskal and hash-table excerpts from the repository and draws the closing graphic from its outline and network files. Set `CHROME` to a compatible headless Chromium executable if automatic detection fails. Use `npm run cards -- Credits` to rebuild just the closing credits.
* The four inserts last four seconds each. `src/render.py` controls cuts, close-ups, the caption strip, the footer insert from take 16, and the seven-second credit hold. Scenes use the narration JSON for timing. Recheck cuts if the narration changes. For a partial rebuild use `npm run render -- 13 15 finish` after rendering all other scenes.
* `src/music.py` synthesizes the score with NumPy. FFmpeg combines the score with the voice, encodes AAC, and joins the 30 fps H.264 scenes. The final picture includes one 120-pixel caption band below the 1920 × 960 capture.
* `npm run check` validates the example calculations, chapters, runtime, subtitle timings and rendered caption bounds. It creates [an 18-frame review sheet](out/frames.jpg). The checks cannot judge pronunciation or replace a playback review.

The project uses sample data. No external submission, deployment or Git commit is performed by these scripts.

## Revision notes

The master uses the same Kokoro voice and speed as Duove. The original browser recordings retain their 60 Hz time base for retiming. The compositor maps recorded actions to the new spoken cues and samples them at 30 fps. The pointer filter tracks the arrow, smooths its path and uses nearby unobstructed frames for the background. It keeps original frames where detection or background matching is uncertain. Map rendering still depends on the captured app's own update speed.

The chapter check reads every video packet and checks presentation times against the exact 30 fps grid. The previous cut remains in the separate demo-video folder.
