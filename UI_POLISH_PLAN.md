# UI Polish Plan

**Overall Progress:** `100%`

## TLDR
Elevate the existing retro aesthetic from "scrappy collage" to a polished, cohesive app — inspired by LennyRPG's dark-theme pixel style. Keep the Nyan Cat, keep the icons, fix the layout discipline. Primary changes: dark theme, Press Start 2P font, rebuilt progress bar, unified card/border system.

## Critical Decisions
- **Font**: Bundle Press Start 2P (.ttf) in project assets; load at startup via `customtkinter.FontManager.load_font()`. No user installation required.
- **Theme direction**: Dark near-black background (like LennyRPG panels) — makes neon accents pop instead of clash. Gold primary border, cyan secondary, matching existing accent palette.
- **Progress bar architecture**: Rewrite so rainbow is a left-to-right fill (rainbow fills as progress increases, dark track behind it). Cat sits at the leading edge of the fill. This is what the reference screenshot shows and why it looks intentional.
- **White square bug**: Canvas `bg` color bleeds through on `stop()` redraw. Fix by setting canvas `bg` to match the dark theme and clipping the rainbow draw to the filled region only.
- **Scope boundary**: Layout structure (sidebar + main, 950×600) stays the same. Only visual polish — colors, fonts, spacing, borders, progress bar internals.

---

## Tasks

- [x] 🟩 **Step 1: Bundle Press Start 2P font**
  - [x] 🟩 Create `assets/fonts/` folder, download `PressStart2P-Regular.ttf` (OFL licensed)
  - [x] 🟩 Add `customtkinter.FontManager.load_font("assets/fonts/PressStart2P-Regular.ttf")` call at app startup (before `App.__init__`)
  - [x] 🟩 Define font size constants in `app.py` (`FONT_TITLE`, `FONT_BODY`, `FONT_SMALL`, `FONT_TINY`) — Press Start 2P reads large so sizes will be smaller than current Courier sizes

- [x] 🟩 **Step 2: Dark theme color palette**
  - [x] 🟩 Redefine `App.COLORS` dict: dark near-black bg (`#0D0D0D`), dark panel (`#1A1A1A`), gold primary (`#FFD700`), cyan secondary (`#00CED1`), pink accent (`#FF69B4`), light text (`#F0F0F0`), muted text (`#888888`), border muted (`#2A2A2A`)
  - [x] 🟩 Set `ctk.set_appearance_mode("dark")`

- [x] 🟩 **Step 3: Apply theme throughout `app.py`**
  - [x] 🟩 Update `_build_sidebar()`: dark panel bg, gold border, updated label/entry/scrollframe colors
  - [x] 🟩 Update `_build_main_content()`: drop zone, options row, progress area, text box, save button — all use new palette and font constants
  - [x] 🟩 Update `_create_transcript_item()`: dark card bg, cyan border, gold hover border, consistent button sizing
  - [x] 🟩 Update all dialog windows (`_rename_transcript_dialog`, `_delete_transcript_dialog`, `_prompt_for_token`): dark bg, consistent button styles

- [x] 🟩 **Step 4: Rewrite `CatProgressBar`**
  - [x] 🟩 Canvas `bg` set to dark theme color (eliminates white square bleed-through)
  - [x] 🟩 Draw a dark rounded track as the full-width base
  - [x] 🟩 Rainbow fill: draw only the filled portion (0 → current progress), clipped to track bounds — stripes are straight horizontal bands, not wavy (wavy looked cheap at small scale)
  - [x] 🟩 Cat draws at the right edge of the filled region (always at the tip of the rainbow)
  - [x] 🟩 Unfilled portion remains the dark track only
  - [x] 🟩 Sparkles render only within the filled region
  - [x] 🟩 `start()` free-bouncing mode: rainbow grows and shrinks with cat position (cat drives the fill)
  - [x] 🟩 `set_progress(pct)` pinned mode: fill width = pct, cat at leading edge — same as before but visually correct now
  - [x] 🟩 `stop()` clears canvas cleanly with no artifacts

- [x] 🟩 **Step 5: Final consistency pass**
  - [x] 🟩 Verify all border widths, corner radii, and padding values are consistent across every widget
  - [x] 🟩 Verify Press Start 2P renders correctly at each size (no clipping, no overflow)
  - [x] 🟩 Verify dark theme has no leftover light-colored widgets (check scrollable frames, entry placeholders, combobox dropdowns)
