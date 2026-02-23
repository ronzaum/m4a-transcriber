# Language Selection for Transcription

**Type:** Improvement  
**Priority:** Normal  
**Effort:** Medium

## TL;DR

Add UI option to select transcription language(s): English only, Hebrew only, or mixed English/Hebrew. Currently hardcoded to English.

## Current State

- Transcription is hardcoded to English (`LANGUAGE = "en"` in `transcriber/engine.py`)
- No user control over language selection
- Mixed-language recordings (e.g., Hebrew + English) may not transcribe accurately

## Expected Outcome

- UI dropdown/selector in main window to choose:
  - English
  - Hebrew
  - English + Hebrew (mixed/auto-detect)
- Selected language(s) passed to transcription engine
- Proper alignment model selected based on language choice

## Relevant Files

- `transcriber/engine.py` - Language constant, `transcribe()` function, alignment model loading
- `app.py` - UI for language selector (dropdown/radio buttons)

## Implementation Notes

- Whisper supports multilingual/auto-detect (`language=None`)
- Alignment models are language-specific:
  - Hebrew alignment model needed for Hebrew segments
  - May need to handle mixed-language alignment (Hebrew model for Hebrew segments, English for English)
  - Or skip alignment for mixed content if not critical
- Consider using `large-v2` or `large-v3` model for better Hebrew support (currently `base`)
- UI placement: near file selection or in a settings area

## Risks

- Alignment step complexity for mixed languages (may need per-segment language detection)
- Hebrew alignment model availability/performance
- User confusion if mixed mode doesn't work perfectly
