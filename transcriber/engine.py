"""
Transcription engine using WhisperX for ASR + speaker diarization.

Takes an m4a file path and returns plain text with "Speaker N: text" format.
Supports English, Hebrew, and mixed-language transcription.
"""

import os
import re
import ssl
from pathlib import Path
from typing import Callable, Optional, Tuple

import whisperx
from whisperx.diarize import DiarizationPipeline
from mutagen import File as MutagenFile
from mutagen.mp4 import MP4

from transcriber.cleaner import clean_transcript

# Fix SSL certificate issues on macOS
try:
    _create_unverified_https_context = ssl._create_unverified_context
except AttributeError:
    pass
else:
    ssl._create_default_https_context = _create_unverified_https_context


# --- Configuration ---

# Device selection: WhisperX/faster-whisper only supports CUDA or CPU (not MPS)
# Note: MPS (Apple Silicon GPU) is not supported by faster-whisper backend
import torch
if torch.cuda.is_available():
    DEVICE = "cuda"  # NVIDIA GPU
    COMPUTE_TYPE = "float16"
else:
    DEVICE = "cpu"  # CPU (including Apple Silicon Macs)
    COMPUTE_TYPE = "int8"  # Required for CPU

BATCH_SIZE = 8
DEFAULT_MODEL = "base"  # base (fast), medium, large-v2 (accurate)


def _validate_m4a(path: str) -> None:
    """Raise ValueError if path is not a valid m4a file."""
    p = Path(path)
    if not p.exists():
        raise ValueError(f"File not found: {path}")
    if not p.is_file():
        raise ValueError(f"Not a file: {path}")
    suffix = p.suffix.lower()
    # Accept .m4a and .m4b (audiobook m4a)
    if suffix not in (".m4a", ".m4b"):
        raise ValueError(f"Expected .m4a or .m4b file, got: {suffix}")


def _speaker_label(raw: str) -> str:
    """Convert pyannote label (e.g. SPEAKER_00) to 'Speaker 1'."""
    m = re.search(r"SPEAKER_(\d+)", raw)
    if m:
        return f"Speaker {int(m.group(1)) + 1}"
    return raw


def _detect_segment_language(text: str) -> str:
    """
    Detect language of text segment based on character analysis.
    
    Args:
        text: Text segment to analyze.
    
    Returns:
        Language code: "he" for Hebrew, "en" for English (default).
    """
    if not text or not text.strip():
        return "en"
    
    # Check for Hebrew Unicode range (\u0590-\u05FF)
    hebrew_chars = sum(1 for char in text if '\u0590' <= char <= '\u05FF')
    total_chars = sum(1 for char in text if char.isalnum() or char in " \t\n")
    
    # If significant Hebrew characters found, consider it Hebrew
    if total_chars > 0 and hebrew_chars / total_chars > 0.1:  # 10% threshold
        return "he"
    
    return "en"


def _extract_audio_duration(audio_path: str) -> float:
    """
    Extract audio duration in seconds from m4a file.
    
    Args:
        audio_path: Path to .m4a or .m4b file.
    
    Returns:
        Duration in seconds, or 0.0 if extraction fails.
    """
    try:
        audio_file = MutagenFile(audio_path)
        if audio_file is not None:
            duration = audio_file.info.length
            return float(duration)
    except Exception:
        # If mutagen fails, try ffprobe as fallback
        try:
            import subprocess
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", audio_path],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                return float(result.stdout.strip())
        except Exception:
            pass
    
    return 0.0


def get_audio_duration(audio_path: str) -> float:
    """Public wrapper — lets app.py extract duration before spawning the transcription thread."""
    return _extract_audio_duration(audio_path)


def transcribe(
    audio_path: str,
    hf_token: str,
    language: Optional[str] = None,
    model: Optional[str] = None,
    progress_callback: Optional[Callable[[str, float], None]] = None,
) -> Tuple[str, float]:
    """
    Transcribe m4a file with speaker diarization.

    Args:
        audio_path: Path to .m4a (or .m4b) file.
        hf_token: Hugging Face token for pyannote diarization model.
        language: Language code ("en", "he", "mixed") or None for auto-detect.
                  "mixed" enables per-segment language detection and alignment.
        model: Whisper model size ("base", "medium", "large-v2"). base=fast, large-v2=accurate.
        progress_callback: Optional callable(stage: str, pct: float) fired at each pipeline
                           stage. Called from the background thread — callers must route UI
                           updates through their event loop (e.g. Tkinter's root.after()).

    Returns:
        Tuple of (transcript_text, audio_duration_seconds).
        Transcript is plain text with 'Speaker N: text' format. No timestamps.
        Duration is in seconds (0.0 if extraction failed).

    Raises:
        ValueError: Invalid file or missing token.
        RuntimeError: Authentication or model access error.
    """
    def _cb(stage: str, pct: float) -> None:
        """Fire the progress callback if one was provided."""
        if progress_callback:
            progress_callback(stage, pct)

    _validate_m4a(audio_path)
    if not hf_token or not hf_token.strip():
        raise ValueError(
            "Hugging Face token is required for speaker diarization.\n\n"
            "1. Get a token at: https://huggingface.co/settings/tokens\n"
            "2. Accept the license at: https://huggingface.co/pyannote/speaker-diarization-community-1\n"
            "3. Set it: export HF_TOKEN=your_token_here"
        )
    
    # Stage 1: load audio + extract duration
    _cb("Loading audio…", 0.05)
    audio_duration = _extract_audio_duration(audio_path)

    # Model selection: base (fast), medium, large-v2 (accurate)
    model_name = model or DEFAULT_MODEL

    # Determine transcription language parameter
    # "mixed" or None -> use None for auto-detect, otherwise use specified language
    transcribe_lang = None if (language == "mixed" or language is None) else language

    # Stage 2: load model + transcribe
    _cb("Loading model…", 0.08)
    whisper_model = whisperx.load_model(model_name, DEVICE, compute_type=COMPUTE_TYPE)
    audio = whisperx.load_audio(audio_path)
    _cb("Transcribing…", 0.15)
    result = whisper_model.transcribe(audio, batch_size=BATCH_SIZE, language=transcribe_lang)
    
    # Get detected language from result if auto-detected
    detected_lang = result.get("language", "en")
    
    # Stage 3: align
    _cb("Aligning…", 0.50)

    # Align - handle single language or mixed mode
    if language == "mixed":
        # Mixed mode: detect language per segment and align separately
        segments = result.get("segments", [])
        if not segments:
            return "", audio_duration
        
        # Group segments by detected language
        lang_groups: dict[str, list] = {}
        for seg in segments:
            text = (seg.get("text") or "").strip()
            if not text:
                continue
            seg_lang = _detect_segment_language(text)
            if seg_lang not in lang_groups:
                lang_groups[seg_lang] = []
            lang_groups[seg_lang].append(seg)
        
        # Align each language group separately
        aligned_segments = []
        for lang_code, seg_list in lang_groups.items():
            try:
                model_a, metadata = whisperx.load_align_model(language_code=lang_code, device=DEVICE)
                aligned = whisperx.align(
                    seg_list, model_a, metadata, audio, DEVICE, return_char_alignments=False
                )
                aligned_segments.extend(aligned.get("segments", []))
            except Exception as e:
                # If alignment model fails (e.g., Hebrew model not available), skip alignment
                # but keep the segments without alignment
                aligned_segments.extend(seg_list)
        
        # Sort segments back by start time to maintain order
        aligned_segments.sort(key=lambda x: x.get("start", 0))
        result = {"segments": aligned_segments, "language": detected_lang}
    else:
        # Single language mode: use detected language or specified language
        align_lang = detected_lang if transcribe_lang is None else language
        try:
            model_a, metadata = whisperx.load_align_model(language_code=align_lang, device=DEVICE)
            result = whisperx.align(
                result["segments"], model_a, metadata, audio, DEVICE, return_char_alignments=False
            )
        except Exception as e:
            # If alignment fails (e.g., Hebrew model not available), skip alignment
            # but continue with transcription
            pass

    # Stage 4: diarize
    _cb("Identifying speakers…", 0.65)
    try:
        diarize_model = DiarizationPipeline(token=hf_token, device=DEVICE)
        diarize_segments = diarize_model(audio)
        result = whisperx.assign_word_speakers(diarize_segments, result)
    except Exception as e:
        error_msg = str(e)
        if "401" in error_msg or "Unauthorized" in error_msg or "restricted" in error_msg.lower():
            raise RuntimeError(
                "HuggingFace authentication failed. Please:\n\n"
                "1. Verify your token is correct: https://huggingface.co/settings/tokens\n"
                "2. Accept the model license: https://huggingface.co/pyannote/speaker-diarization-community-1\n"
                "   (Click 'Agree and access repository')\n"
                "3. Make sure your token has 'read' access\n"
                f"\nOriginal error: {error_msg}"
            ) from e
        raise

    segments = result.get("segments", [])
    if not segments:
        return ("", audio_duration)

    # 4. Merge consecutive segments by speaker; format as "Speaker N: text"
    lines: list[str] = []
    prev_speaker: str | None = None
    current_texts: list[str] = []

    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        raw_speaker = seg.get("speaker") or "SPEAKER_00"
        speaker = _speaker_label(raw_speaker)

        if speaker == prev_speaker:
            current_texts.append(text)
        else:
            if current_texts:
                lines.append(f"{prev_speaker}: {' '.join(current_texts)}")
            prev_speaker = speaker
            current_texts = [text]

    if current_texts:
        lines.append(f"{prev_speaker}: {' '.join(current_texts)}")

    raw_output = "\n\n".join(lines)

    # Stage 5: clean
    _cb("Cleaning…", 0.90)
    cleaned_output = clean_transcript(raw_output, language=language)

    _cb("Done", 1.0)
    return cleaned_output, audio_duration
