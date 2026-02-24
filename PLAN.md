# Feature Implementation Plan — Speaker Quote Preview

**Overall Progress:** `100%`

## TLDR
Add a short quote from each speaker's first utterance to the naming dialog, so the user can identify who is who before assigning names. Change is entirely within `_show_speaker_naming_dialog()` in `app.py` — no other files touched.

## Critical Decisions
- **Source of quote**: First line matching `Speaker N: <text>` in `self._transcription` — already in memory, no extra I/O
- **Truncation**: 80 characters max, ellipsis appended if longer
- **Layout**: Muted `CTKLabel` on a second row beneath the combobox, indented to align with it
- **Dialog height**: Increase per-speaker row height allocation to accommodate the extra label line
- **RPG icons**: Cycle through a fixed list of retro RPG character emojis (🧙 🧝 💂 🧟 🧌) — one icon per speaker row, shown in the dialog only, not written to the transcript

---

## Tasks

- [x] 🟩 **Step 1: Extract first quote per speaker**
  - [x] 🟩 Before building rows, scan `self._transcription` line-by-line with `re.match(r"^(Speaker \d+):\s*(.+)", line)` to build a `dict[speaker_label → first_utterance]`
  - [x] 🟩 Truncate each quote to 80 chars + `"…"` if longer

- [x] 🟩 **Step 2: Add RPG icon + quote label to each speaker row in the dialog**
  - [x] 🟩 Define `_SPEAKER_ICONS = ["🧙", "🧝", "💂", "🧟", "🧌"]` constant on the class; cycle with `icon = _SPEAKER_ICONS[i % len(_SPEAKER_ICONS)]`
  - [x] 🟩 Add the icon as a `CTKLabel` at `column=0` in the speaker row (before the speaker label), `font size=18`
  - [x] 🟩 Add a second grid row per speaker: `CTKLabel` with the truncated quote, `text_color=COLORS["text_muted"]`, smaller font, indented to align under the combobox
  - [x] 🟩 Updated `dlg_height` calculation: per-speaker allocation increased from `52` to `74`

