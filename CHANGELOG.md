# Changelog

## [Unreleased]

### Added
- Transcript history sidebar - view all previously saved transcripts
- Transcript metadata tracking - stores word count, audio duration, timestamps
- Click-to-load transcripts - click any transcript in sidebar to open it
- Rename transcripts - edit transcript titles directly from sidebar
- Automatic transcript cleaning - removes duplicates, fillers, fixes formatting
- Token input dialog - enter HuggingFace token in-app (no env var required)
- Retro gaming UI theme - beige/colorful design with animated purple cat progress bar
- Audio duration extraction - automatically tracks original m4a file duration
- Auto-save to transcripts folder - defaults to `~/Documents/m4a-transcripts/`

### Changed
- UI layout - now uses 2-column layout with persistent sidebar
- Save flow - automatically saves metadata and refreshes transcript list
- Window size - increased to 950x600 to accommodate sidebar

### Fixed
- PATH handling - ensures ffmpeg is found when running as app bundle
- Error handling - improved error messages and recovery
- Type hints - added proper type annotations throughout
- Import organization - moved Path import to top level
