# Changelog

## [Unreleased]

### Added

#### Coaching & Cognitive Analytics
- **Coaching tab** — new `[ COACHING ]` tab alongside `[ TRANSCRIPT ]`, with jump buttons at the bottom of each view to switch between them
- **⚡ COACHING MODE button** — in options row; glows gold when active; app behaves exactly as before when off
- **RPG performance review** — after each save, a background thread generates a coaching file (`{name}_coaching.md`) in the same folder as the transcript. Format: LEVEL / SCORE / TREND → CORE SUMMARY → WEAKNESS DETECTED → STRATEGIC ADJUSTMENTS → NEXT REP CHALLENGE
- **8-dimension cognitive scoring** — deterministic linguistic marker scoring (no LLM) across: Attribution Style, Failure Response, Challenge Orientation, Effort Framing, Feedback Utilization, Identity Plasticity, Emotional Regulation, Learning Orientation Density
- **Longitudinal metrics** — moving average (last 10), volatility index (last 5 std dev), growth slope (linear regression last 10), delta from previous session, phase (Baseline / Intervention / Convergence)
- **Coaching narrative via Ollama** — local LLM (default `llama3.2:3b`), free, no API cost, works offline
- **Philosopher system** — drop `.txt` files in `/philosophies/` with `ROLE:` and `NAME:` headers; zero code changes needed. Included: Guru: Carol Dweck, Wizard: Zevi Arnovitz
- **Wizard vs Guru framing** — Wizards (builders/skill teachers) get craft-oriented critique; Gurus (mindset/principles) get wisdom-oriented critique; each philosopher gets a mini-section in the review
- **Retro Canvas charts** — radar chart (8 dimensions), moving average line chart, volatility bar, slope/stats panel; all drawn on `tkinter Canvas`, no matplotlib
- **Sidebar score indicators** — 🟢 (delta ≥ +0.5) / 🔴 (delta ≤ -0.5) / 🟡 (stable) prepended to transcript titles; hover shows Score / Slope / Volatility tooltip
- **⚡ RE-ANALYSE button** — on coaching tab, re-triggers full analysis on any transcript (past or current)
- **Speaker cross-reference** — speaker names stored per-transcript in metadata; click a speaker name to see all transcripts they appear in (popup)
- **Retroactive speaker rename** — ✏️ Rename Speaker button on transcript view; edits `.txt` file in place throughout, updates metadata

#### Save Flow
- **Auto-save** replaces manual "Save as .txt" button — save triggers automatically after the speaker naming dialog
- **Filename format** — `{keyword} - {Speaker1}, {Speaker2}` (keyword typed in dialog: interview, brainstorm, meeting, etc.)
- **Speaker names stored in metadata** — each transcript entry now includes `speaker_names: []`

#### New files
- `analysis/philosophy_loader.py` — scans `/philosophies/*.txt` at runtime
- `analysis/linguistic_markers.json` — marker definitions for all 8 cognitive dimensions
- `analysis/scoring_engine.py` — deterministic scoring + longitudinal computation
- `analysis/coaching_generator.py` — Ollama integration, Wizard/Guru prompt templates
- `analysis/charts.py` — retro Canvas chart widgets
- `philosophies/carol_dweck.txt` — Guru: Carol Dweck (Growth Mindset)
- `philosophies/zevi_arnovitz.txt` — Wizard: Zevi Arnovitz (AI-assisted building workflow)

### Changed
- **Save flow** — auto-save after speaker naming replaces the manual save button
- **Speaker naming dialog** — now includes keyword/type input field at the top; renamed to "Name & Save"
- **Window size** — 980×660 to accommodate coaching tab and charts
- **`save_transcript()`** — now returns full metadata entry dict (was `str`); accepts optional `speaker_names` param
- **`requirements.txt`** — added `ollama>=0.3.0`, `numpy>=1.24.0`

### Added
- Speaker naming dialog - after each transcription, assign real names to detected speakers before saving
- Speaker quote preview - dialog shows each speaker's first utterance so you can identify who's who
- RPG character icons - cycling icons (🧙 🧝 💂 🧟 🧌) per speaker row in naming dialog
- Speaker history - past speaker names persist across sessions (`speakers.json`); auto-populated in dropdown
- "Ron" always available as a quick-pick in every speaker dropdown
- Transcript history sidebar - view all previously saved transcripts
- Transcript metadata tracking - stores word count, audio duration, timestamps
- Click-to-load transcripts - click any transcript in sidebar to open it
- Rename transcripts - edit transcript titles directly from sidebar
- Delete transcripts - with confirmation dialog, clears editor if active
- Sidebar search filter - real-time title filtering
- Automatic transcript cleaning - removes duplicates, fillers, fixes formatting
- Token input dialog - enter HuggingFace token in-app, persisted to macOS Keychain
- Token auto-retry - detects 401 errors, prompts for new token, retries automatically
- Audio duration extraction - automatically tracks original m4a file duration
- Auto-save to transcripts folder - defaults to `~/Documents/m4a-transcripts/`
- Language selector - English, Hebrew, or Mixed per-segment detection
- Model selector - base (fast), medium, large-v2 (accurate)
- Stage progress labels - shows current pipeline step and estimated time remaining
- Press Start 2P pixel font - bundled in `assets/fonts/`, auto-installed on first run

### Changed
- UI theme - dark retro style (near-black background, gold + cyan accents) replacing beige
- Progress bar - rainbow is now a left-to-right fill with Nyan Cat riding the leading edge; no more wavy pattern or white square artefact
- Nyan Cat sprite - redrawn as proper side-profile (pink face front, grey pop-tart body left)
- All dialogs - unified style via shared `_make_dialog()` helper (rename, delete, token)
- UI layout - 2-column layout with persistent sidebar
- Save flow - automatically saves metadata and refreshes transcript list
- Window size - 950x600 to accommodate sidebar

### Fixed
- Progress bar white square - canvas `bg` now matches app background, eliminating bleed-through
- PATH handling - ensures ffmpeg is found when running as app bundle
- Error handling - improved error messages and recovery
