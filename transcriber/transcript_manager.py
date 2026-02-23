"""
Transcript manager - handles storage, retrieval, and metadata for saved transcripts.
"""

import json
import uuid
import warnings
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

METADATA_FILENAME = "transcripts_metadata.json"


def get_transcripts_folder() -> Path:
    """
    Get the transcripts folder path (~/Documents/m4a-transcripts/).
    Creates folder if it doesn't exist.
    
    Returns:
        Path to transcripts folder.
    """
    # Try Documents folder first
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


def load_metadata() -> Dict[str, List[Dict]]:
    """
    Load transcript metadata from JSON file.
    
    Returns:
        Dictionary with 'transcripts' list. Empty dict if file doesn't exist or is corrupted.
    """
    metadata_path = get_metadata_path()
    
    if not metadata_path.exists():
        return {"transcripts": []}
    
    try:
        with open(metadata_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Ensure 'transcripts' key exists
            if "transcripts" not in data:
                data["transcripts"] = []
            return data
    except (json.JSONDecodeError, IOError):
        # Corrupted or unreadable - return empty
        return {"transcripts": []}


def save_metadata(metadata: Dict[str, List[Dict]]) -> None:
    """
    Save transcript metadata to JSON file.
    
    Args:
        metadata: Dictionary with 'transcripts' list.
    """
    metadata_path = get_metadata_path()
    
    try:
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
    except IOError as e:
        # Warn but don't crash - user can still save file manually
        warnings.warn(f"Failed to save transcript metadata: {e}", UserWarning)


def calculate_word_count(text: str) -> int:
    """
    Calculate word count from transcript text.
    
    Args:
        text: Transcript text.
    
    Returns:
        Number of words.
    """
    if not text or not text.strip():
        return 0
    # Split by whitespace and filter empty strings
    words = [w for w in text.split() if w.strip()]
    return len(words)


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to MM:SS or HH:MM:SS.
    
    Args:
        seconds: Duration in seconds.
    
    Returns:
        Formatted string (e.g., "05:30" or "1:05:30").
    """
    if seconds <= 0:
        return "00:00"
    
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"


def save_transcript(
    transcript_text: str,
    title: str,
    audio_duration_seconds: float,
    original_m4a_path: Optional[str] = None
) -> str:
    """
    Save transcript to file and update metadata.
    
    Args:
        transcript_text: The transcript text content.
        title: Title/filename (without .txt extension).
        audio_duration_seconds: Duration of original audio in seconds.
        original_m4a_path: Optional path to original m4a file.
    
    Returns:
        Path to saved transcript file.
    """
    transcripts_folder = get_transcripts_folder()
    
    # Ensure title doesn't have .txt extension
    title = title.replace(".txt", "")
    
    # Create filename
    filename = f"{title}.txt"
    file_path = transcripts_folder / filename
    
    # Handle duplicate filenames
    counter = 1
    while file_path.exists():
        filename = f"{title}_{counter}.txt"
        file_path = transcripts_folder / filename
        counter += 1
    
    # Write transcript file
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(transcript_text)
    except IOError as e:
        raise IOError(f"Failed to write transcript file: {e}") from e
    
    # Calculate word count
    word_count = calculate_word_count(transcript_text)
    
    # Create metadata entry
    transcript_entry = {
        "id": str(uuid.uuid4()),
        "title": title,
        "file_path": str(file_path),
        "word_count": word_count,
        "audio_duration_seconds": audio_duration_seconds,
        "created_at": datetime.now().isoformat(),
        "original_m4a_path": original_m4a_path,
    }
    
    # Update metadata
    metadata = load_metadata()
    metadata["transcripts"].append(transcript_entry)
    save_metadata(metadata)
    
    return str(file_path)


def get_transcript_list() -> List[Dict]:
    """
    Get list of all transcripts with metadata.
    
    Returns:
        List of transcript dictionaries, sorted by created_at (newest first).
    """
    metadata = load_metadata()
    transcripts = metadata.get("transcripts", [])
    
    # Sort by created_at (newest first)
    transcripts.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    
    return transcripts


def load_transcript(file_path: str) -> Optional[str]:
    """
    Load transcript content from file.
    
    Args:
        file_path: Path to transcript file.
    
    Returns:
        Transcript text content, or None if file doesn't exist.
    """
    try:
        path = Path(file_path)
        if not path.exists():
            return None
        
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except IOError:
        return None


def rename_transcript(transcript_id: str, new_title: str) -> bool:
    """
    Rename a transcript (updates filename and metadata).
    
    Args:
        transcript_id: UUID of transcript to rename.
        new_title: New title (without .txt extension).
    
    Returns:
        True if successful, False otherwise.
    """
    metadata = load_metadata()
    transcripts = metadata.get("transcripts", [])
    
    # Find transcript
    transcript = None
    for t in transcripts:
        if t.get("id") == transcript_id:
            transcript = t
            break
    
    if not transcript:
        return False
    
    # Clean new title
    new_title = new_title.replace(".txt", "").strip()
    if not new_title:
        return False
    
    old_file_path = Path(transcript["file_path"])
    transcripts_folder = get_transcripts_folder()
    
    # Create new filename
    new_filename = f"{new_title}.txt"
    new_file_path = transcripts_folder / new_filename
    
    # Handle duplicates
    counter = 1
    while new_file_path.exists() and new_file_path != old_file_path:
        new_filename = f"{new_title}_{counter}.txt"
        new_file_path = transcripts_folder / new_filename
        counter += 1
    
    # Rename file
    try:
        if old_file_path.exists():
            old_file_path.rename(new_file_path)
    except IOError:
        return False
    
    # Update metadata
    transcript["title"] = new_title
    transcript["file_path"] = str(new_file_path)
    
    save_metadata(metadata)
    return True


def delete_transcript(transcript_id: str) -> bool:
    """
    Delete a transcript (file and metadata entry).
    
    Args:
        transcript_id: UUID of transcript to delete.
    
    Returns:
        True if successful, False otherwise.
    """
    metadata = load_metadata()
    transcripts = metadata.get("transcripts", [])
    
    # Find and remove transcript
    transcript = None
    for i, t in enumerate(transcripts):
        if t.get("id") == transcript_id:
            transcript = transcripts.pop(i)
            break
    
    if not transcript:
        return False
    
    # Delete file
    try:
        file_path = Path(transcript["file_path"])
        if file_path.exists():
            file_path.unlink()
    except IOError:
        pass  # Continue even if file deletion fails
    
    # Save updated metadata
    save_metadata(metadata)
    return True
