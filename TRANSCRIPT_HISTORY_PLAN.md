# Feature Implementation Plan

**Overall Progress:** `100%`

## TLDR

Add a left sidebar that displays all previously saved transcripts with title, word count, and audio duration. Clicking a transcript loads it into the text area. Transcripts are auto-saved to `~/Documents/m4a-transcripts/` folder with metadata persisted in JSON.

## Critical Decisions

- **Storage location**: `~/Documents/m4a-transcripts/` - Standard user documents folder, auto-created if missing
- **Metadata format**: JSON file in transcripts folder - Simple, human-readable, easy to debug
- **Duration extraction**: During transcription (not on save) - Ensures we have duration even if original m4a is deleted
- **UI placement**: Left sidebar, always visible - Non-collapsible for quick access
- **Save flow**: "Save As" dialog defaults to transcripts folder - User still chooses filename/location, but guided to standard location

## Tasks

- [x] 🟩 **Step 1: Audio duration extraction**
  - [x] 🟩 Add `mutagen` dependency to requirements.txt
  - [x] 🟩 Create helper function to extract duration from m4a file
  - [x] 🟩 Modify `transcribe()` to extract and return duration along with transcript text

- [x] 🟩 **Step 2: Transcript manager module**
  - [x] 🟩 Create `transcriber/transcript_manager.py`
  - [x] 🟩 Implement `get_transcripts_folder()` - returns `~/Documents/m4a-transcripts/` path, creates if missing
  - [x] 🟩 Implement `load_metadata()` - reads JSON, handles missing/corrupted file
  - [x] 🟩 Implement `save_transcript()` - writes transcript file + updates metadata JSON
  - [x] 🟩 Implement `get_transcript_list()` - returns list of transcripts with title, word count, duration
  - [x] 🟩 Implement `load_transcript()` - reads transcript file content
  - [x] 🟩 Implement `rename_transcript()` - updates filename and metadata

- [x] 🟩 **Step 3: Update save flow**
  - [x] 🟩 Modify `_save()` to default to transcripts folder in "Save As" dialog
  - [x] 🟩 After save, calculate word count from transcript text
  - [x] 🟩 Store transcript metadata (title, word count, duration, file path, timestamp)
  - [x] 🟩 Refresh sidebar transcript list after save

- [x] 🟩 **Step 4: Left sidebar UI**
  - [x] 🟩 Modify `_build_ui()` to use 2-column layout (sidebar + main content)
  - [x] 🟩 Create sidebar frame (fixed width ~250px, retro gaming style)
  - [x] 🟩 Create scrollable transcript list widget
  - [x] 🟩 Display each transcript: title, duration (MM:SS), word count
  - [x] 🟩 Style transcript items with retro gaming colors (beige, colorful accents)

- [x] 🟩 **Step 5: Load transcript functionality**
  - [x] 🟩 Add click handler to transcript list items
  - [x] 🟩 Load transcript file content on click
  - [x] 🟩 Replace text area content with loaded transcript
  - [x] 🟩 Update save button state (enable, show it's an existing transcript)

- [x] 🟩 **Step 6: Rename functionality**
  - [x] 🟩 Add rename button/context menu to transcript items
  - [x] 🟩 Show rename dialog (input field)
  - [x] 🟩 Update filename and metadata JSON
  - [x] 🟩 Refresh sidebar display

- [x] 🟩 **Step 7: App initialization**
  - [x] 🟩 Load transcript metadata on app start
  - [x] 🟩 Populate sidebar with existing transcripts
  - [x] 🟩 Handle empty state (no transcripts yet)
