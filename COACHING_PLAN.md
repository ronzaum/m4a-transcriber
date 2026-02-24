# Feature Implementation Plan — Philosophy-Based Coaching & Cognitive OS Analytics

**Overall Progress:** `100%`

---

## TLDR

Extend the M4A Transcriber with a background coaching engine that scores transcripts across 8 cognitive dimensions, generates a Wizard/Guru-framed RPG performance review using a local Ollama LLM, and surfaces everything through a new Coaching tab, retro Canvas charts, and sidebar score indicators. Auto-save replaces the manual save button. Philosophy teachers live in `/philosophies/*.txt` files with `ROLE`/`NAME` headers — zero code changes to add a new one.

---

## Critical Decisions

- **LLM:** Ollama (local, free, no API cost). Default model: `llama3.2:3b`. Graceful fallback if not installed.
- **Charts:** Custom `tkinter Canvas` drawing — no matplotlib, no lag, retro aesthetic by default.
- **Score storage:** Embedded in existing `transcripts_metadata.json` — no new folders or files for scoring.
- **Save trigger:** Auto-save fires after speaker naming dialog. Manual "Save as .txt" button removed.
- **Filename format:** `keywords - Speaker1, Speaker2` (keyword typed in speaker dialog; speakers appended from naming).
- **Coaching file:** `{transcript_stem}_coaching.md` saved alongside `.txt` in same transcripts folder.
- **Retroactive edits:** Speaker rename edits `.txt` file in place (find-replace throughout content).
- **Wizard vs Guru framing:** Different LLM prompt templates per role; different display headers in coaching output.
- **Coaching mode:** Button in options row (glows when active). When off, app behaves exactly as before.
- **Speaker cross-reference:** Popup overlay listing all transcripts containing a clicked speaker name.
- **Sidebar indicators:** 🟢 delta ≥ +0.5 / 🔴 delta ≤ -0.5 / 🟡 otherwise / blank if no score yet.
- **Phase logic:** 0–10 transcripts = Baseline / 10–20 = Intervention / 20+ = Convergence. Auto-calculated, no manual switching.

---

## Tasks

---

### PHASE 1 — Foundation

- [x] 🟩 **Step 1: Folder Architecture & Philosophy Loader**
  - [x] 🟩 Confirm `/philosophies/` exists (already has `carol_dweck.txt`, `zevi_arnovitz.txt`)
  - [x] 🟩 Create `/analysis/` folder
  - [x] 🟩 Write `load_philosophies()` utility — scans `/philosophies/*.txt`, parses `ROLE:` and `NAME:` headers, returns list of `{role, name, content}` dicts
  - [x] 🟩 Raise clear error if a file is missing required headers; skip and log, never crash

- [x] 🟩 **Step 2: Extend `transcript_manager.py`**
  - [x] 🟩 Add `speaker_names: list[str]` field to metadata schema
  - [x] 🟩 Add `cognitive_scores` block to metadata schema
  - [x] 🟩 Add `save_coaching_file(transcript_path, coaching_text)`
  - [x] 🟩 Add `load_coaching_file(transcript_path)`
  - [x] 🟩 Add `get_transcripts_by_speaker(speaker_name)`
  - [x] 🟩 Add `update_speaker_names_in_file(transcript_id, old_name, new_name)`
  - [x] 🟩 Update `save_transcript()` to accept and store `speaker_names` list

---

### PHASE 2 — Save Flow Redesign

- [x] 🟩 **Step 3: Auto-Save After Speaker Naming Dialog**
  - [x] 🟩 Add keyword input field to speaker naming dialog
  - [x] 🟩 Compose filename as `{keywords} - {Speaker1}, {Speaker2}`
  - [x] 🟩 Auto-save on confirm — no file dialog, no manual button
  - [x] 🟩 Manual "Save as .txt" button removed
  - [x] 🟩 Store `speaker_names` list in metadata at save time
  - [x] 🟩 Refresh sidebar after save

---

### PHASE 3 — Scoring Engine

- [x] 🟩 **Step 4: `linguistic_markers.json`**
  - [x] 🟩 All 8 dimensions defined with fixed + growth markers and weights

- [x] 🟩 **Step 5: `scoring_engine.py`**
  - [x] 🟩 `score_transcript(text)` — deterministic marker scoring
  - [x] 🟩 `compute_longitudinal()` — moving avg, volatility, slope, delta, phase, level, trend
  - [x] 🟩 `get_score_indicator()` / `get_score_tooltip()` for sidebar

---

### PHASE 4 — Coaching Generation

- [x] 🟩 **Step 6: Ollama Integration + Coaching Generator**
  - [x] 🟩 Add `ollama` to `requirements.txt`
  - [x] 🟩 Create `/analysis/coaching_generator.py`
  - [x] 🟩 `check_ollama_available()` — ping local Ollama, return bool; if unavailable, coaching tab shows install instructions
  - [x] 🟩 Build Guru prompt template: wisdom/principles framing ("Guru [Name] perceives…")
  - [x] 🟩 Build Wizard prompt template: craft/skill framing ("Wizard [Name] sees in your approach…")
  - [x] 🟩 `generate_coaching(transcript_text, dimension_scores, philosophies, longitudinal_stats) → str` — calls Ollama, returns RPG-format markdown (≤500 words)
  - [x] 🟩 RPG output format: LEVEL / SCORE / TREND block → CORE SUMMARY → WEAKNESS DETECTED → STRATEGIC ADJUSTMENTS → NEXT REP CHALLENGE → per-philosophy mini-sections (one per loaded philosopher)

- [x] 🟩 **Step 7: Background Coaching Thread**
  - [x] 🟩 After `save_transcript()` completes, spawn daemon thread: score → generate coaching → save coaching file → update metadata with scores
  - [x] 🟩 Transcript save must never fail due to coaching error — wrap entire coaching thread in try/except
  - [x] 🟩 On completion: `self.after(0, ...)` to refresh coaching tab if it's currently visible
  - [x] 🟩 If coaching thread fails: coaching tab shows "Analysis pending." with retry button

---

### PHASE 5 — UI: Navigation & Coaching Tab

- [x] 🟩 **Step 8: Tab Navigation + Coaching Mode Button**
  - [x] 🟩 Add two navigation buttons at top of main content area: `[ TRANSCRIPT ]` and `[ COACHING ]` — retro pixel style, active state glows in accent color
  - [x] 🟩 Add jump button at bottom of transcript view: `▼ VIEW COACHING` — navigates to coaching tab for current transcript
  - [x] 🟩 Add jump button at bottom of coaching view: `▲ VIEW TRANSCRIPT` — navigates back
  - [x] 🟩 Add `[ ⚡ COACHING MODE ]` button in options row — glows gold when on, grey when off; when off, coaching thread never runs and coaching tab is hidden

- [x] 🟩 **Step 9: Coaching Tab Content — RPG Summary**
  - [x] 🟩 Coaching tab shows current transcript's coaching `.md` rendered in retro-styled text area
  - [x] 🟩 If no coaching file exists yet: show "Analysis pending." or "Enable Coaching Mode to generate."
  - [x] 🟩 When loading a past transcript from sidebar, load its coaching file into coaching tab
  - [x] 🟩 Add "Re-analyse" button on coaching tab to trigger coaching thread on demand (for past transcripts with no coaching or to refresh)

---

### PHASE 6 — Charts

- [x] 🟩 **Step 10: Cognitive Metrics Dashboard (Canvas Charts)**
  - [x] 🟩 Build `CoachingCharts` widget — `tkinter Canvas`, pixel borders, retro color palette
  - [x] 🟩 **Radar chart:** 8-axis polygon, current transcript scores, labelled axes, filled with accent color at low opacity
  - [x] 🟩 **Moving average line chart:** overall score over time (last 10 transcripts), polyline on Canvas, x = transcript index, y = score
  - [x] 🟩 **Volatility bar:** progress bar style, fill reflects std deviation of last 5 scores
  - [x] 🟩 **Slope indicator:** text label — `▲ Accelerating` / `■ Flat` / `▼ Declining` based on regression slope threshold
  - [x] 🟩 Charts render only when score data exists; placeholder text otherwise

---

### PHASE 7 — Sidebar & Speaker Features

- [x] 🟩 **Step 11: Sidebar Score Indicators**
  - [x] 🟩 Prepend score emoji to each transcript title in sidebar: 🟢 / 🔴 / 🟡 / blank (no score)
  - [x] 🟩 Add tooltip on hover: `"Score: 3.8 | Slope: +0.12 | Volatility: 0.34"`

- [x] 🟩 **Step 12: Speaker Cross-Reference Popup**
  - [x] 🟩 Speaker names in transcript view and coaching output are clickable labels
  - [x] 🟩 On click: open popup overlay listing all transcripts containing that speaker (from `get_transcripts_by_speaker()`)
  - [x] 🟩 Each entry in popup is clickable — loads that transcript

- [x] 🟩 **Step 13: Retroactive Speaker Rename**
  - [x] 🟩 Add rename speaker option when viewing a past transcript (button or right-click on speaker label)
  - [x] 🟩 Dialog: old name → new name input
  - [x] 🟩 Calls `update_speaker_names_in_file()` — edits `.txt` in place, updates metadata
  - [x] 🟩 Refreshes sidebar and current transcript view

---

### PHASE 8 — Polish & Safety

- [x] 🟩 **Step 14: Error Handling & Graceful Degradation**
  - [x] 🟩 Ollama not installed: coaching tab shows friendly install instructions, app functions normally
  - [x] 🟩 Philosophy folder empty: coaching generates without philosopher sections, no crash
  - [x] 🟩 Scoring fails: metadata gets no score entry, sidebar shows no indicator, coaching tab shows "Analysis pending."
  - [x] 🟩 Coaching off: zero coaching code runs, zero performance impact, app identical to original

- [x] 🟩 **Step 15: `requirements.txt` Update**
  - [x] 🟩 Add `ollama`
  - [x] 🟩 Add `numpy` (for regression/std in longitudinal metrics)
