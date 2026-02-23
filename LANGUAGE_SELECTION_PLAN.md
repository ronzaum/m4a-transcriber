# Language Selection Feature Implementation Plan

**Overall Progress:** `75%`

## TLDR

Add language selection UI (English/Hebrew/Mixed) to transcription feature. Support per-segment language detection and alignment for mixed-language audio. Upgrade to `large-v2` model for better Hebrew support. Make cleaning rules language-aware.

## Critical Decisions

- **Per-segment language detection**: Text-based detection (check Hebrew Unicode) - simplest approach
- **Model caching**: Reload alignment models each time - simplest, no caching complexity
- **Error handling**: Skip alignment for Hebrew segments if model fails - graceful degradation
- **UI label**: "Mixed" instead of long description - cleaner UI
- **Model upgrade**: Use `large-v2` instead of `base` - better Hebrew accuracy (trade-off: slower)
- **Cleaning rules**: Language-aware per segment - apply English rules only to English text

## Tasks:

- [x] 🟩 **Step 1: Update transcription engine (`transcriber/engine.py`)**
  - [x] 🟩 Change `MODEL_NAME` from `"base"` to `"large-v2"`
  - [x] 🟩 Update `transcribe()` signature: add `language: str | None = None` parameter
  - [x] 🟩 Add `_detect_segment_language(text: str) -> str` helper (Hebrew Unicode check)
  - [x] 🟩 Update transcription call: pass `language` to `model.transcribe()` (use `None` for "mixed")
  - [x] 🟩 Implement per-segment language detection and grouping logic
  - [x] 🟩 Implement multi-language alignment: load models per language group, align separately, merge
  - [x] 🟩 Add error handling: skip alignment for Hebrew if model fails to load

- [x] 🟩 **Step 2: Add language selector UI (`app.py`)**
  - [x] 🟩 Add `self._language: str = "en"` instance variable (default: English)
  - [x] 🟩 Create language selector widget (`CTkComboBox`) in `_build_main_content()`
  - [x] 🟩 Options: `["English", "Hebrew", "Mixed"]` → values `["en", "he", "mixed"]`
  - [x] 🟩 Place selector near file selection area (top of main content)
  - [x] 🟩 Update `_process()` method: pass `self._language` to `transcribe()` call

- [x] 🟩 **Step 3: Make cleaning rules language-aware (`transcriber/cleaner.py`)**
  - [x] 🟩 Update `clean_transcript()` signature: add `language: str | None = None` parameter
  - [x] 🟩 Add `_detect_segment_language(text: str) -> str` helper (same as engine)
  - [x] 🟩 Modify cleaning loop: detect language per segment before applying rules
  - [x] 🟩 Apply English-specific rules only to English segments (fillers, misspellings, capitalization)
  - [x] 🟩 Keep universal rules for all segments (duplicate word removal, basic formatting)
  - [x] 🟩 Update `transcribe()` call in `engine.py`: pass detected language to `clean_transcript()`

- [ ] 🟥 **Step 4: Testing & validation**
  - [ ] 🟥 Test English-only audio (should work as before)
  - [ ] 🟥 Test Hebrew-only audio (should transcribe and align correctly)
  - [ ] 🟥 Test mixed audio (should detect languages per segment and align appropriately)
  - [ ] 🟥 Verify error handling: Hebrew alignment model failure doesn't crash app
  - [ ] 🟥 Verify UI: language selector appears and selection persists during transcription
