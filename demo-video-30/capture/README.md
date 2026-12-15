# Record the Streamlit walkthrough

Run `bash run.sh` here to record all chapters, or choose a range below. The script records to `out/` and overwrites the corresponding numbered source clips. Back up any takes to keep first. No application source files or data files are changed.

## Requirements

* Linux with Bash, Xvfb, Node.js, FFmpeg with X11 capture and libx264, and the app's working Python environment in the repository's `.venv`.
* A Playwright installation with its bundled full Chromium browser. The capture machine used Playwright 1.64.0-alpha-1790635538000 from the local Playwright CLI. The script also resolves a locally installed Playwright dependency. Install it here with `npm install --no-save --package-lock=false --prefix . playwright` and `npx playwright install chromium` if needed.
* Access to the usual map tile servers for street imagery. The model data and routes come from the unmodified app. Each group starts a fresh browser session.
* Check framing when using a different Chromium build. The tested browser starts its web content at physical pixel 109. The FFmpeg input offset in `capture.cjs` depends on the browser chrome height.

## Individual takes

```sh
bash run.sh 1 4
bash run.sh 5 7
bash run.sh 8 9
bash run.sh 10 10
bash run.sh 11 11
ENTRY=ending.cjs bash run.sh 12 13
ENTRY=ending.cjs bash run.sh 14 15
ENTRY=ending.cjs bash run.sh 16 16
```

Change `PORT` and `DISPLAY_ID` together if running groups concurrently, for example `PORT=8871 DISPLAY_ID=182 bash run.sh 11 11`. The standard values are 8866 and 177. Inspect the corresponding log files in `out/` if the local server or display fails to launch.

## Verification

The recordings are 1920 × 960 at 60 fps. The compositor adds 120 pixels below them for captions. Playwright moves the mouse, types values and presses application controls. A temporary pointer overlay follows those events because Xvfb's native cursor is hidden. The video contains no reconstructed maps or simulated calculations. The running app controls its own animation cadence. Network speed, browser updates, or a different window scale may affect timings and canvas grid coordinates. Check the fee cell, route labels, truck recommendation, and selected project site after any new recording.

* Scene 8 shows ₱22,885.71 and two trips.
* Scene 9 applies the trailer and then the lower-cost supplier.
* Scene 10 uses zero capacity to demonstrate validation, restores 15 tons, and changes the Tagum Branch to Butuan Branch 10-wheeler fee to ₱100,000. The resulting route passes Valencia and Cagayan de Oro.
* Scene 11 passes through Valencia Depot en route to Surigao Project Site.
* Scene 16 is an insert of the application's Replay intro button.
