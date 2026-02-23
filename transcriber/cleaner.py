"""
Transcript cleaning module - applies language-aware cleaning rules to transcription output.

Rules applied in order:
1. Duplicate word removal (stuttering) - universal
2. Grammar & fragment fixes - English only
3. Capitalization - English only
4. Formatting (one sentence per line) - universal
5. Filler removal - English only
6. Commentary line removal - English only
7. Hyphenation fixes - English only
8. Common STT misspellings - English only
"""

import re
from typing import List, Optional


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


def clean_transcript(text: str, language: Optional[str] = None) -> str:
    """
    Apply language-aware cleaning rules to transcript text.
    
    Args:
        text: Raw transcript text with speaker labels (e.g., "Speaker 1: text")
        language: Language mode ("en", "he", "mixed") or None for auto-detect per segment
    
    Returns:
        Cleaned transcript text
    """
    if not text or not text.strip():
        return text
    
    # Split by speaker segments, clean each, then rejoin
    lines = text.split("\n\n")
    cleaned_lines = []
    
    for line in lines:
        if not line.strip():
            continue
        
        # Preserve speaker labels
        speaker_match = re.match(r"^(Speaker \d+):\s*(.+)$", line)
        if speaker_match:
            speaker_label = speaker_match.group(1)
            content = speaker_match.group(2)
            
            # Detect language for this segment if in mixed mode
            seg_lang = language
            if language == "mixed" or language is None:
                seg_lang = _detect_segment_language(content)
            
            # Apply universal cleaning rules (always)
            content = _remove_duplicate_words(content)
            
            # Apply language-specific rules only for English segments
            if seg_lang == "en" or seg_lang is None:
                content = _fix_grammar_fragments(content)
                content = _remove_fillers(content)
                content = _fix_hyphenation(content)
                content = _fix_common_misspellings(content)
                content = _format_sentences(content)
                content = _capitalize_sentences(content)
                
                # Remove commentary lines (English only)
                if _is_commentary_only(content):
                    continue
            else:
                # For Hebrew: only apply basic formatting (no capitalization, no English-specific rules)
                content = _format_sentences(content)
            
            cleaned_lines.append(f"{speaker_label}: {content}")
        else:
            # No speaker label, clean directly
            # Detect language for this segment if in mixed mode
            seg_lang = language
            if language == "mixed" or language is None:
                seg_lang = _detect_segment_language(line)
            
            # Apply universal cleaning rules (always)
            cleaned = _remove_duplicate_words(line)
            
            # Apply language-specific rules only for English segments
            if seg_lang == "en" or seg_lang is None:
                cleaned = _fix_grammar_fragments(cleaned)
                cleaned = _remove_fillers(cleaned)
                cleaned = _fix_hyphenation(cleaned)
                cleaned = _fix_common_misspellings(cleaned)
                cleaned = _format_sentences(cleaned)
                cleaned = _capitalize_sentences(cleaned)
                
                if not _is_commentary_only(cleaned):
                    cleaned_lines.append(cleaned)
            else:
                # For Hebrew: only apply basic formatting
                cleaned = _format_sentences(cleaned)
                cleaned_lines.append(cleaned)
    
    return "\n\n".join(cleaned_lines)


def _remove_duplicate_words(text: str) -> str:
    """Remove speech-to-text stuttering (duplicate words)."""
    # Common duplicate patterns
    patterns = [
        (r'\bthe the\b', 'the'),
        (r'\bthe the the\b', 'the'),
        (r'\ba a\b', 'a'),
        (r'\ba a a\b', 'a'),
        (r'\band and\b', 'and'),
        (r'\bor or\b', 'or'),
        (r'\bto to\b', 'to'),
        (r'\bto to to\b', 'to'),
        (r'\bfor for\b', 'for'),
        (r'\bwith with\b', 'with'),
        (r'\bon on\b', 'on'),
        (r'\bI I\b', 'I'),
        (r'\byou you\b', 'you'),
        (r'\bwe we\b', 'we'),
        (r'\bthey they\b', 'they'),
        (r'\bit it\b', 'it'),
        (r'\bthat that\b', 'that'),
        (r'\bof your of your\b', 'of your'),
    ]
    
    result = text
    for pattern, replacement in patterns:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    
    # Remove word-word patterns (e.g., "good good", "quick quick")
    result = re.sub(r'\b(\w+)\s+\1\b', r'\1', result, flags=re.IGNORECASE)
    
    # Remove phrase-level duplicates
    result = re.sub(r'\bthe latest the latest\b', 'the latest', result, flags=re.IGNORECASE)
    
    return result


def _fix_grammar_fragments(text: str) -> str:
    """Fix obvious grammar fragments."""
    # Fix "let me I think" -> "I think"
    text = re.sub(r'\blet me I think\b', 'I think', text, flags=re.IGNORECASE)
    
    # Fix "is there we have" -> "We have"
    text = re.sub(r'\bis there we have\b', 'We have', text, flags=re.IGNORECASE)
    
    # Fix "fill in the" -> "filling in the"
    text = re.sub(r'\bfill in the\b', 'filling in the', text, flags=re.IGNORECASE)
    
    return text


def _remove_fillers(text: str) -> str:
    """Remove filler words that add no meaning."""
    # Common fillers
    fillers = [
        r'\bum\b', r'\buh\b', r'\bmhmm\b',
        r'\bokay\b(?=\s|$)',  # "okay" at end of sentence
        r'\byeah\b(?=\s|$)',   # "yeah" at end
        r'\bso\b(?=\s)',       # "so" as filler (be careful)
        r'\byou know\b',
        r'\bwell\b(?=\s|,)',
        r'\bI mean\b',
        r'\ball right\b',
    ]
    
    result = text
    for filler in fillers:
        # Remove standalone fillers, but keep if part of larger phrase
        result = re.sub(filler + r'(?=\s|$|,)', '', result, flags=re.IGNORECASE)
    
    # Clean up extra spaces
    result = re.sub(r'\s+', ' ', result)
    
    return result.strip()


def _fix_hyphenation(text: str) -> str:
    """Fix common compound words and hyphenation issues."""
    fixes = [
        (r'\bendtoend\b', 'end-to-end'),
        (r'\bhanddrawn\b', 'hand-drawn'),
        (r'\bhighle\b', 'high-level'),
        (r'\bwellunded\b', 'well-funded'),
        (r'\b(\d+)(page|year|day|hour|minute)\b', r'\1-\2'),  # 200page -> 200-page
    ]
    
    result = text
    for pattern, replacement in fixes:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    
    return result


def _fix_common_misspellings(text: str) -> str:
    """Fix universal STT misspellings."""
    fixes = {
        'allgether': 'altogether',
        'wellunded': 'well-funded',
        'automative': 'automotive',
        'glossery': 'glossary',
    }
    
    result = text
    for wrong, correct in fixes.items():
        result = re.sub(r'\b' + wrong + r'\b', correct, result, flags=re.IGNORECASE)
    
    return result


def _format_sentences(text: str) -> str:
    """Format: one sentence per line, no blank lines."""
    # Split by sentence endings
    sentences = re.split(r'([.!?]+)\s*', text)
    
    # Rejoin sentences with proper punctuation
    result = []
    for i in range(0, len(sentences) - 1, 2):
        if i + 1 < len(sentences):
            sentence = (sentences[i] + sentences[i + 1]).strip()
            if sentence:
                result.append(sentence)
        elif sentences[i].strip():
            result.append(sentences[i].strip())
    
    return ' '.join(result) if result else text


def _capitalize_sentences(text: str) -> str:
    """Capitalize first word of each sentence."""
    # Split by sentence endings
    sentences = re.split(r'([.!?]+)\s*', text)
    
    result = []
    for i in range(0, len(sentences) - 1, 2):
        if i + 1 < len(sentences):
            sentence = (sentences[i] + sentences[i + 1]).strip()
            if sentence:
                # Capitalize first letter
                sentence = sentence[0].upper() + sentence[1:] if len(sentence) > 1 else sentence.upper()
                result.append(sentence)
        elif sentences[i].strip():
            sentence = sentences[i].strip()
            sentence = sentence[0].upper() + sentence[1:] if len(sentence) > 1 else sentence.upper()
            result.append(sentence)
    
    return ' '.join(result) if result else text


def _is_commentary_only(text: str) -> bool:
    """Check if line is only commentary/acknowledgment."""
    commentary_patterns = [
        r'^(Great|Thank you|Sure|Absolutely|Yeah|Okay|Right|Got it)[.!]?$',
        r'^(Thanks|Sure thing|No problem)[.!]?$',
    ]
    
    text_clean = text.strip()
    for pattern in commentary_patterns:
        if re.match(pattern, text_clean, flags=re.IGNORECASE):
            return True
    
    return False
