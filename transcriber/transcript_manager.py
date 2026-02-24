"""
Transcript manager - handles storage, retrieval, and metadata for saved transcripts.

Extended for coaching feature:
  - speaker_names field added to metadata entries
  - cognitive_scores block added to metadata entries (embedded, no separate folder)
  - save_coaching_file / load_coaching_file for _coaching.md files
  - get_transcripts_by_speaker for cross-reference popup
  - update_speaker_names_in_file for retroactive in-place rename
  - update_transcript_scores for background coaching thread
  - save_transcript now returns the full metadata entry dict
"""

import json
import re
import uuid
import warnings
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

METADATA_FILENAME = "transcripts_metadata.json"
SPEAKERS_FILENAME = "speakers.json"


def get_transcripts_folder() -> Path:
    """
    Get the transcripts folder path (~/Documents/m4a-transcripts/).
    Creates folder if it doesn't exist.
    """
    documents_folder = Path.home() / "Documents"
    if documents_folder.exists():
        docs_path = documents_folder / "m4a-transcripts"
        docs_path.mkdir(parents=True, exist_ok=True)
        return docs_path

    # Fallback to app directory if Documents doesn't exist
    app_path = Path(__file__).parent.parent / "transcripts"
    app_path.mkdir(parents=True, exist_ok=True)
    return app_path


def get_metadata_path() -> Path:
    """Get path to metadata JSON file."""
    return get_transcripts_folder() / METADATA_FILENAME


def get_speakers_path() -> Path:
    """Get path to speaker history JSON file."""
    return get_transcripts_folder() / SPEAKERS_FILENAME


def load_speakers() -> List[str]:
    """Load persisted speaker name history."""
    path = get_speakers_path()
    if not path.exists():
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return [s for s in data if isinstance(s, str) and s.strip()]
    except (json.JSONDecodeError, IOError):
        pass
    return []


def save_speakers(names: List[str]) -> None:
    """Persist speaker name history to disk (deduped, order preserved)."""
    seen: set = set()
    deduped: List[str] = []
    for name in names:
        name = name.strip()
        if name and name not in seen:
            seen.add(name)
            deduped.append(name)

    path = get_speakers_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(deduped, f, indent=2, ensure_ascii=False)
    except IOError as e:
        warnings.warn(f"Failed to save speaker history: {e}", UserWarning)


def load_metadata() -> Dict[str, List[Dict]]:
    """Load transcript metadata from JSON file."""
    metadata_path = get_metadata_path()

    if not metadata_path.exists():
        return {"transcripts": []}

    try:
        with open(metadata_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "transcripts" not in data:
                data["transcripts"] = []
            return data
    except (json.JSONDecodeError, IOError):
        return {"transcripts": []}


def save_metadata(metadata: Dict[str, List[Dict]]) -> None:
    """Save transcript metadata to JSON file."""
    metadata_path = get_metadata_path()
    try:
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
    except IOError as e:
        warnings.warn(f"Failed to save transcript metadata: {e}", UserWarning)


def calculate_word_count(text: str) -> int:
    """Count words in transcript text."""
    if not text or not text.strip():
        return 0
    return len([w for w in text.split() if w.strip()])


def format_duration(seconds: float) -> str:
    """Format seconds to MM:SS or HH:MM:SS."""
    if seconds <= 0:
        return "00:00"
    hours   = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs    = int(seconds % 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def save_transcript(
    transcript_text: str,
    title: str,
    audio_duration_seconds: float,
    original_m4a_path: Optional[str] = None,
    speaker_names: Optional[List[str]] = None,
) -> Dict:
    """
    Save transcript to file and update metadata.

    Args:
        transcript_text        : The transcript text content.
        title                  : Title/filename (without .txt extension).
        audio_duration_seconds : Duration of original audio in seconds.
        original_m4a_path      : Optional path to original m4a file.
        speaker_names          : Optional list of speaker names confirmed in dialog.

    Returns:
        Full metadata entry dict (includes 'id' and 'file_path').
        Raises IOError if the file could not be written.
    """
    transcripts_folder = get_transcripts_folder()

    # Sanitize title for filesystem
    title = title.replace(".txt", "").strip()
    if not title:
        title = "Recording"

    # Handle duplicate filenames
    filename  = f"{title}.txt"
    file_path = transcripts_folder / filename
    counter   = 1
    while file_path.exists():
        filename  = f"{title}_{counter}.txt"
        file_path = transcripts_folder / filename
        counter  += 1

    # Write transcript file
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(transcript_text)
    except IOError as e:
        raise IOError(f"Failed to write transcript file: {e}") from e

    # Build metadata entry
    transcript_entry: Dict = {
        "id":                      str(uuid.uuid4()),
        "title":                   Path(filename).stem,
        "file_path":               str(file_path),
        "word_count":              calculate_word_count(transcript_text),
        "audio_duration_seconds":  audio_duration_seconds,
        "created_at":              datetime.now().isoformat(),
        "original_m4a_path":       original_m4a_path,
        "speaker_names":           speaker_names or [],
        "cognitive_scores":        None,   # filled later by background coaching thread
    }

    metadata = load_metadata()
    metadata["transcripts"].append(transcript_entry)
    save_metadata(metadata)

    return transcript_entry


def get_transcript_list() -> List[Dict]:
    """Get all transcripts sorted by created_at (newest first)."""
    metadata    = load_metadata()
    transcripts = metadata.get("transcripts", [])
    transcripts.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return transcripts


def load_transcript(file_path: str) -> Optional[str]:
    """Load transcript content from file. Returns None if file not found."""
    try:
        path = Path(file_path)
        if not path.exists():
            return None
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except IOError:
        return None


def rename_transcript(transcript_id: str, new_title: str) -> bool:
    """Rename a transcript file and update its metadata entry."""
    metadata    = load_metadata()
    transcripts = metadata.get("transcripts", [])

    transcript = next((t for t in transcripts if t.get("id") == transcript_id), None)
    if not transcript:
        return False

    new_title = new_title.replace(".txt", "").strip()
    if not new_title:
        return False

    old_file_path      = Path(transcript["file_path"])
    transcripts_folder = get_transcripts_folder()
    new_filename       = f"{new_title}.txt"
    new_file_path      = transcripts_folder / new_filename

    counter = 1
    while new_file_path.exists() and new_file_path != old_file_path:
        new_filename  = f"{new_title}_{counter}.txt"
        new_file_path = transcripts_folder / new_filename
        counter      += 1

    try:
        if old_file_path.exists():
            old_file_path.rename(new_file_path)
    except IOError:
        return False

    transcript["title"]     = new_title
    transcript["file_path"] = str(new_file_path)
    save_metadata(metadata)
    return True


def delete_transcript(transcript_id: str) -> bool:
    """Delete a transcript file and its metadata entry. Also removes coaching file if present."""
    metadata    = load_metadata()
    transcripts = metadata.get("transcripts", [])

    transcript = None
    for i, t in enumerate(transcripts):
        if t.get("id") == transcript_id:
            transcript = transcripts.pop(i)
            break

    if not transcript:
        return False

    # Delete transcript file
    try:
        file_path = Path(transcript["file_path"])
        if file_path.exists():
            file_path.unlink()
        # Delete coaching file if it exists
        coaching_path = _coaching_file_path(str(file_path))
        if coaching_path and coaching_path.exists():
            coaching_path.unlink()
    except IOError:
        pass

    save_metadata(metadata)
    return True


# ---------------------------------------------------------------------------
# Coaching file helpers
# ---------------------------------------------------------------------------

def _coaching_file_path(transcript_path: str) -> Optional[Path]:
    """Return path to the coaching .md file for a given transcript path."""
    if not transcript_path:
        return None
    p = Path(transcript_path)
    return p.parent / f"{p.stem}_coaching.md"


def save_coaching_file(transcript_path: str, coaching_text: str) -> bool:
    """
    Save the coaching markdown file alongside the transcript.

    File name: {transcript_stem}_coaching.md
    Same folder as the transcript .txt file.

    Returns True on success, False on failure.
    """
    path = _coaching_file_path(transcript_path)
    if not path:
        return False
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(coaching_text)
        return True
    except IOError as e:
        warnings.warn(f"Failed to save coaching file: {e}", UserWarning)
        return False


def load_coaching_file(transcript_path: str) -> Optional[str]:
    """
    Load the coaching markdown file for a given transcript.

    Returns the coaching text, or None if no coaching file exists yet.
    """
    path = _coaching_file_path(transcript_path)
    if not path or not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except IOError:
        return None


# ---------------------------------------------------------------------------
# Scoring updates (called by background coaching thread)
# ---------------------------------------------------------------------------

def update_transcript_scores(transcript_id: str, scores_dict: dict) -> bool:
    """
    Store computed cognitive scores in the metadata entry for a transcript.

    Called from the background coaching thread after scoring completes.
    The scores_dict should contain dimension_scores, overall_score, volatility,
    slope, delta, phase, level, trend from the scoring engine.

    Returns True on success, False if transcript not found.
    """
    metadata    = load_metadata()
    transcripts = metadata.get("transcripts", [])

    for t in transcripts:
        if t.get("id") == transcript_id:
            t["cognitive_scores"] = scores_dict
            save_metadata(metadata)
            return True

    return False


# ---------------------------------------------------------------------------
# Speaker cross-reference
# ---------------------------------------------------------------------------

def get_transcripts_by_speaker(speaker_name: str) -> List[Dict]:
    """
    Return all transcripts that list a given speaker name in their metadata.

    Matches against the speaker_names list in each metadata entry.
    Case-insensitive.

    Returns list of transcript metadata dicts, newest first.
    """
    speaker_lower = speaker_name.strip().lower()
    if not speaker_lower:
        return []

    all_transcripts = get_transcript_list()
    matched = []

    for t in all_transcripts:
        names = t.get("speaker_names") or []
        if any(n.strip().lower() == speaker_lower for n in names):
            matched.append(t)

    return matched


# ---------------------------------------------------------------------------
# Retroactive speaker rename (edits .txt file in place)
# ---------------------------------------------------------------------------

def update_speaker_names_in_file(
    transcript_id: str,
    old_name: str,
    new_name: str,
) -> bool:
    """
    Rename a speaker throughout a transcript file and update metadata.

    Performs find-replace on the .txt content:
        "old_name: text" → "new_name: text"

    Also updates the speaker_names list in the metadata entry.

    Args:
        transcript_id : UUID of the transcript to update.
        old_name      : Current speaker name (as it appears in the file).
        new_name      : New name to replace it with.

    Returns:
        True on success, False if transcript not found or file error.
    """
    old_name = old_name.strip()
    new_name = new_name.strip()

    if not old_name or not new_name or old_name == new_name:
        return False

    metadata    = load_metadata()
    transcripts = metadata.get("transcripts", [])
    transcript  = next((t for t in transcripts if t.get("id") == transcript_id), None)

    if not transcript:
        return False

    file_path = Path(transcript.get("file_path", ""))
    if not file_path.exists():
        return False

    # Read, replace, write
    try:
        content = file_path.read_text(encoding="utf-8")
        # Replace "old_name: " at the start of lines (speaker label pattern)
        pattern = re.compile(r"^" + re.escape(old_name) + r":", re.MULTILINE)
        new_content = pattern.sub(f"{new_name}:", content)

        if new_content == content:
            return False  # Nothing was replaced

        file_path.write_text(new_content, encoding="utf-8")
    except IOError as e:
        warnings.warn(f"Failed to update speaker names in file: {e}", UserWarning)
        return False

    # Update metadata speaker_names list
    names = transcript.get("speaker_names") or []
    if old_name in names:
        idx = names.index(old_name)
        names[idx] = new_name
    elif old_name not in names and new_name not in names:
        # Old name wasn't tracked (pre-feature transcript); just add the new one
        names.append(new_name)
    transcript["speaker_names"] = names

    save_metadata(metadata)
    return True
