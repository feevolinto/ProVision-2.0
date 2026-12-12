# KICKOFF — how to run this with Claude Code

## 1. Install once
- Python 3.10+ (python.org). UI packages install into a project venv: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
- Git (git-scm.com)
- VS Code (code.visualstudio.com). On Windows, tick **"Add to PATH"** during install so the `code` command works. On macOS: VS Code → Command Palette → *Shell Command: Install 'code' command in PATH*.
- Claude Code (terminal) — and optionally the Claude Code extension for VS Code
- Optional, for a GitHub backup: GitHub CLI (`gh`), signed in with `gh auth login`

## 2. Start
1. Unzip this folder somewhere, e.g. `Documents/mindanao-supply-network`.
2. Open a terminal **in that folder** and run `claude`.
3. Type `/agents` — you should see **project-manager, dev-core, dev-algorithms, dev-ui**.
4. Paste the **setup prompt**:
```
You are the Lead described in CLAUDE.md. My name for the header comments is: <YOUR NAME>.
Do CLAUDE.md §5.1 now: check tools, init the git repo, make the first commit,
ask me about a private GitHub repo, then open the project in VS Code and stop.
```
5. VS Code opens on the project. Install the recommended extensions when it asks (Python, Claude Code).
6. In VS Code, open the terminal (**Ctrl+`**) and run `claude --continue` to resume the same session inside VS Code (or open the Claude Code extension panel).

## 3. Build prompt (paste inside VS Code)
```
Continue as the Lead. Run the rest of Phase 0, then launch Phase 1 with dev-core,
dev-algorithms and dev-ui in parallel. After Phase 1, run the verification gate and commit.
Then do Phase 2 integration, run the gate again, commit, and tag phase-2.
Stop after Phase 2 and report using CLAUDE.md §4.6. Do not start Phase 3 until I say so.
```

## 4. Logging decisions and changes while building
Start the message with one of these words so the Lead routes it to the project manager first:
```
Decision: use Prim instead of Kruskal
Change: destination dropdown should list project sites first
New: add a button that exports the current route to a text file
Log: instructor approved using sorted() for Kruskal
```
Other useful messages: `Status` · `Run the gate` · `Start Phase 3` · `Roll back the last round`

## 5. Running things yourself in VS Code
Run and Debug panel (Ctrl+Shift+D) has: **Run ProVision (Streamlit)**, **Self-test (headless)**, **All tests**, **Restriction check**. The Testing panel (beaker icon) also finds the unit tests.

## 6. Before the live demo
- [ ] Verify every corridor distance in Google Maps; set `verified=true` in `data/edges.csv` (or tell the Lead: `Log: corrected distances ...`)
- [ ] Set the current diesel price in `data/config.json`
- [ ] Ask your instructor about `sorted()` in Kruskal (D-012)
- [ ] **Self-test** passes; tag `demo-ready`
- [ ] Click through every panel on the demo laptop at its real screen resolution
- [ ] Read `docs/DEMO_SCRIPT.md`; be able to explain each `src/` file
- [ ] Record a backup screen video of the full demo
