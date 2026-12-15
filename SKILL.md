---
name: launch-video
description: Make a short launch or promo video for an app (LinkedIn, Reels, TikTok, X) in Remotion, synced to a free local AI voiceover, with screens rebuilt from the project's own UI components. Use when the user asks for a launch video, product video, pitch video, demo reel or social video for their app.
---

# Launch video protocol

The goal is a 20 to 40 second video that sells **this** project: its real screens, its real features, its
own look. Everything is made in code and is free to use commercially (Remotion, a local voice model,
music generated in code). The first run of this protocol was `duove-pitch` in the Duove repo
(`~/Desktop/FRESHMAN/VACATION/Duove/duove-pitch`); copy files from there when it exists.

Work in 5 phases. Phase 1 asks; phases 2 to 5 run without stopping once the answers are in.

---

## Phase 1: Learn the project, then grill the user

### 1a. Find the facts yourself first (never ask the user for these)

- **What it does:** README, routes, pages. List every real feature in one line each.
- **Who it's for, and its tone:** a SaaS tool, a personal app, a game, a dev tool? The tone drives the voice, music and hook.
- **The design system:** the design doc if there is one (`DESIGN.md` or similar), Tailwind config and version,
  shared UI primitives (`Card.tsx`, `Button.tsx` and so on), brand colors, fonts, logo file. Note the **banned** styles.
- **Components to reuse:** presentational components that render from props alone (no fetching, no router)
  can be copied into the video as-is. That is what makes the screens look real.
- **Mock data:** a preview/mock folder, seed data or fixtures give realistic content for the screens.
- **Live URL** for the call to action, from deploy configs or the README.
- **Machine:** Node version, `uv`, `ffmpeg`, a GPU (a GPU only makes the voice faster), free disk space (about 4 GB the first time).

### 1b. Ask the decisions, in rounds, each with a recommendation (yes = accept it)

Round 1 (all independent):
1. **Platform and size.** LinkedIn feed: 1080x1350 (4:5). Reels, TikTok, Shorts: 1080x1920 (9:16). X or YouTube: 1920x1080 (16:9). 60fps.
2. **Length.** 20 to 25 s is punchy; 30 to 40 s fits a demo with more features. This sets the word count (Phase 2).
3. **Hook**, picked to fit the product (recommend one, say why the others don't fit):
   - *Pain-to-Solution Shatter:* the messy "before" (scattered tools, notes, tabs) breaks apart and the app lands. Fits apps that replace many things.
   - *Command-K Prompt Trigger:* a command bar types a request and the app does it. Only if the app really has a command bar or prompt.
   - *Kinetic Stat Flip:* a big number flips up. **Only with real numbers** (users, time saved). Never invent stats.
   - *3D Z-Axis Slam:* the product slams in from depth. Generic; fallback when nothing else fits.
4. **Hero feature** for the cursor-click demo: the most visual or emotional one. The next 3 features go in the bento.
5. **Brand rules vs. motion effects.** If the design system bans glows, gradients or blur, keep the app screens exactly on spec and allow those effects only on the video's background and in transitions (a faint dot grid, one soft brand-colored light, blur only during the whip-pan, a shimmer only on the logo).
6. **Captions:** yes by default. Most people watch social video muted.
7. **Demo data:** made-up people and content only, never the user's real data.
8. **Call to action:** the URL, and whether it's live, a waitlist or coming soon. Never claim "free" or other facts you don't know.
9. **Voice and budget.** Default: Kokoro (below), free for commercial use. Paid services' free plans are often **non-commercial only**; a launch video for your own product is commercial. Check the license before recommending any service.
10. **Music:** generated in code by default (no copyright risk). Sound effects only from files the user provides.
11. **Git:** which branch, what to commit (source only; ignore `node_modules/`, `out/`, `.env`, generated audio). Follow the repo's own git rules.

Round 2 (depends on round 1):
- **The script** (Phase 2), for approval before generating the voice.
- **How the product's name is said.** Ask, then write it as phonemes for the voice.
- **Research claims** if the user wants credibility: find real studies and verify each one online.
  Claim what the research supports (the *behavior* helps), never that the app is proven to work.

If the user pastes an API key into the chat, say it's now exposed, keep it in a git-ignored `.env`
(`chmod 600`), and remind them to revoke it when done.

---

## Phase 2: Script and voice

### Script

- **4 beats, one per line:** 1. Hook, 2. Hero feature demo, 3. Three secondary features (bento), 4. CTA.
- **Word count from the target length:** Kokoro `af_heart` at 1.05x speaks about 2.6 words a second, plus
  about 0.35 s between lines. 50 words came out at 21.6 s; 89 words at 32 s. Add the 1.6 s logo hold.
- Every visual moment needs a **spoken word to land on** ("attach your **song**", "seal it with **flowers**").
  Write the script so each feature has a distinct verb or noun.
- Plain, natural sentences. No em dashes. Only claims the product really delivers.
- Save it as `script.txt`, one beat per line.

### Voice: Kokoro (Apache 2.0, runs locally, unlimited)

Copy `scripts/kokoro-tts.py` and `scripts/generate-voice.mjs` from `duove-pitch`. What they do:

- `kokoro-tts.py` is a `uv` script (Python 3.12 is installed automatically, separate from the system Python):
  ```python
  # /// script
  # requires-python = ">=3.10,<3.13"
  # dependencies = ["kokoro>=0.9.4", "soundfile", "numpy", "pip"]
  # ///
  ```
  It runs `KPipeline(lang_code="a")`, speaks each line separately, puts a 0.35 s silence between lines,
  and reads **word timestamps straight from Kokoro** (`result.tokens[*].start_ts / end_ts`, offset by
  the audio already written). No Whisper needed. It skips punctuation tokens.
- `generate-voice.mjs` swaps hard words for Kokoro's pronunciation syntax, `[Duove](/dˈuwʌv/)`
  (the link text shows in the captions, the phonemes are what's said; diphthongs are single letters:
  `O` = oʊ, `A` = eɪ, `I` = aɪ, `W` = aʊ), runs the Python script, then
  `ffmpeg -af loudnorm=I=-16:TP=-1.5:LRA=11` so the voice is at a standard loudness.
- Output: `public/voiceover.mp3` and `public/voiceover-timestamps.json` = `{ duration, words: [{ word, start, end }] }`.
- Voice: `af_heart` (warm, natural) for personal or consumer apps; try `am_michael` or `af_bella` for a crisper SaaS tone.
- Run: `node scripts/generate-voice.mjs "$(cat script.txt)"`. Print the words with their times and read them back.

### Music: written in code

Copy `scripts/make-music.py` (numpy only). It reads the voice length and writes `public/music.mp3`:
soft chords, a plucked arpeggio from bar 2, a quiet pulse, light echo and a low-pass. To fit the project,
change `BPM` and `CHORDS` (MIDI notes):
- warm or personal: 80 to 90 BPM, major 7th and 9th chords (Fmaj9, Am7, Dm9, Bbmaj9)
- energetic SaaS or dev tool: 110 to 124 BPM, a firmer pulse on every beat, minor chords
- calm or health: 70 BPM, fewer notes, no pulse

Mix: music at about 0.16 volume under the voice (about 16 dB quieter), raised to about 0.34 after the last word, out over the last 50 frames.

---

## Phase 3: Build

### Project setup

```sh
V=$(npm view remotion version)
npm i remotion@$V @remotion/cli@$V @remotion/google-fonts@$V react react-dom <icon library the app uses>
npm i -D typescript @types/react @types/react-dom
```
- **Pin every `@remotion/*` package to the exact same version** (no `^`).
- **Tailwind:** match the app's major version. v3: `@remotion/tailwind` + `enableTailwind` in
  `remotion.config.ts` + a copy of the app's `tailwind.config` (with `content: ["./src/**/*.{ts,tsx}"]`).
  v4: `@remotion/tailwind-v4`. No `postcss.config.js` needed.
- **Font:** if the app uses the system font, use a Google font that looks like it (Inter, Roboto) via
  `@remotion/google-fonts`, so the render looks the same on every machine. If the app has a brand font, load that.
- npm 11+ may skip install scripts (`esbuild`); check with `node -e "require('esbuild')"`. It's usually fine.

### Files

```
src/index.ts          registerRoot
src/Root.tsx          <Composition>; calculateMetadata fetches the timestamps JSON for the length,
                      and getStaticFiles() checks if public/sfx/*.mp3 exist
src/timing.ts         cue finder, spring config, ease helpers
src/LaunchPitch.tsx   background, scenes, captions, audio, the whip-blur SVG filter
src/components/       Stage.tsx (Background, AppScale, Perspective, Source, Cursor), Captions.tsx
src/scenes/           Hook, Demo, Bento, Outro
src/app/              exact copies of the app's components and helpers (keep the folder layout so imports still work)
public/               logo, mock images, voiceover, music, sfx/
```

### Fit the video to the project

- **Colors, radius, type, buttons, badges** all come from the app's classes, copied from its components.
  The background is the app's darkest surface (or its lightest, for a light app).
  The accent is the app's one brand color. Never bring in a color the app doesn't use.
- **App screens:** render them at the app's real size (for example 600px wide) and scale up
  (`AppScale`: `transform: scale(1.6)`, origin top left, centered). The app's own proportions stay correct.
- **Copied components:** replace `<img>` with Remotion's `<Img>` (so the frame waits for the image), remove
  router links and data fetching, and turn CSS transitions into values driven by the current frame.
- **Light apps:** use a light canvas and dark captions; the same rules apply.
- **Respect the design doc** on the screens: if it bans something (emoji, uppercase labels, a gray for body text), it's banned in the video too.

### Timing: everything hangs on words

```ts
export const f = (s: number) => Math.round(s * 60);
// find a word, searching only after `after` (words repeat: "Duove", "letter", "question")
const at = (text: string, after = -1) => { /* first word whose key startsWith(text) past index `after` */ };
```
- Find each beat's first word first (`at("answer", duove.index)`), then the cues inside it.
- **Scene changes land 4 to 12 frames before their word** so the picture arrives with the syllable:
  shatter = beat 2 word - 6, click = demo verb - 4, whip = beat 3 word - 12, collapse = beat 4 word - 8.
- Composition length = `f(duration + 1.6)`.
- Throw an error when a cue word is missing, so a script change can't silently break the timing.

### Motion rules

- **Spring for every reveal:** `{ damping: 14, stiffness: 200, mass: 0.8 }`. Moves that must not bounce
  (camera, whip): `Easing.bezier(0.65, 0, 0.35, 1)` or a spring with `damping: 22`.
- **No plain cross-fades.** Things move in space: tossed in, dropped, zoomed through, whipped, fallen back.
  Opacity only goes along with a move.
- **3D:** `perspective: 1200px` on the stage.
- **Background:** the canvas color, a dot grid drifting about 0.18 px a frame with a radial mask, one soft
  brand-color light (opacity about 0.09) that wanders slowly.
- **Hook (shatter):** the headline lands word by word (springs, `rotateX` from -70°), cards are tossed onto a pile on their words
  (from the side and close to the camera), a slow 5% push-in, and they tense for 8 frames. Then each card becomes 4 clip-path shards
  that fly out from the middle of the frame and spin in 3D over 30 frames.
- **Demo:** the product screen drops in with `rotateX(32deg) translateZ(-900px)` to flat, its tiles staggered by 4 frames.
  An SVG cursor arcs to the target, presses (scale 0.82) with a ring spreading out, then the camera zooms through
  the clicked element (`transform-origin` at its center, scale up to 3.4 while the next view grows from 0.3).
  The next view **grows as parts arrive** (each section's height follows its spring), and the camera keeps it in
  frame and above the captions.
- **Whip-pan:** one shared progress over 16 frames. The old scene goes to `translateX(-1400px)`, the new one comes from +1400,
  both with `filter: url(#whip-blur)`, an SVG `feGaussianBlur stdDeviation="{sin(pi*p)*46} 0"` (blur only along the move).
- **Bento:** 3 cards. Each lights up on its own phrase (border in the brand color at 40%) while the others step back to 42% opacity.
  Something changes inside each card on its word (a flip, a bar filling, a check).
- **Outro:** the claim lands word by word, then lifts away. The logo turns in (scale and `rotate(-35deg)` to flat), the wordmark
  gets one pass of light (`background-clip: text`, a moving highlight band over 48 frames), then the tagline, the button and the URL, each on its word.

### Layout rules

- Keep a **caption zone** (for 1080x1350: y 1150 to 1290) that no screen enters. The research or source line sits just above it (y 1080 to 1100).
- Captions: up to 4 words a page, a new page at a pause over 0.22 s, each word pops in as it's said, the current word
  in the accent color, 46px bold. Hide captions where the same words are already on screen as big type (hook, outro).
- Headlines: `textWrap: "balance"` so no word sits alone on a line.
- A tall screen: a viewport mask (`mask-image` linear to transparent over the last 70px above the caption zone).
- Type sizes come from the app's scale times the screen scale; headlines about 60px, outro claim about 80px, wordmark about 104px.
- **Research sources:** a short line, "Claim · Author, Year", in the app's secondary text color; full references in the caption.

---

## Phase 4: Check

1. `npx tsc --noEmit`: zero errors.
2. Bundle once and render stills from the bundle (much faster than re-bundling each time):
   ```sh
   npx remotion bundle --out-dir=out/bundle
   F=(150 330 470 600 760 900 1100 1300)   # zsh: use an array, a plain string won't split
   for fr in $F; do npx remotion still out/bundle LaunchPitch out/stills/$fr.jpg --frame=$fr --scale=0.5 --log=error; done
   ffmpeg -framerate 1 -pattern_type glob -i 'out/stills/*.jpg' -vf "scale=330:-1,tile=6x3:padding=6:color=white" -frames:v 1 out/stills/sheet.jpg
   ```
   Pick frames at each cue and halfway through each transition. Look at the contact sheet.
3. **Look for:** a word alone on a line, clipped content (a spring never reaches exactly 1, so stop clipping at > 0.995),
   empty boxes waiting for content, grid items squeezed because a wrapper lost its `col-span`, content in the caption zone,
   text too small to read on a phone (under about 20px), states that don't match the words, anything that breaks the design doc.
4. Fix, re-bundle, re-check only the frames you changed.
5. Render: `npx remotion render LaunchPitch out/<name>.mp4 --crf=18`.
6. Check the file: `ffprobe` (size, fps, length, an audio stream), `volumedetect` (voice mean around -17 dB),
   and a strip of 6 frames taken from the MP4 itself.

You can't listen to audio. Tell the user the exact second to check the product name's pronunciation.

---

## Phase 5: Hand off

- `README.md`: how to regenerate (`npm run voice`, `npm run music`, `npm run render`), how the timing works, where the copied components come from.
- `linkedin-caption.md` (or the platform's post): what it is, why it exists, the call to action, references if any.
  Under the platform's limit (LinkedIn 3,000 characters). No em dashes or emoji unless the user wants them.
- `.gitignore`: `.env`, `node_modules/`, `out/`, generated voice and music.
- Commit following the repo's rules. Don't push unless asked.
- Tell the user: the output path, the hook and why, the script, what's still theirs to do (revoke keys, add sound effects and re-render, push).

## Mistakes already made once

- Picking a voice service before checking its free plan allows commercial use.
- A cue finder that takes the first match: words repeat across beats. Search after each beat's start.
- `col-span` on an inner element instead of the grid child: the card gets squeezed.
- A panel laid out at full height before its parts arrive: an empty box. Grow it instead.
- The voice too quiet next to the music: normalize the voice first, then set the music about 16 dB under it (measure both with `volumedetect`).
- A zsh `for` loop over a plain string variable runs once. Use an array.
- `--vsync` is gone in new ffmpeg; use `-fps_mode passthrough`.
