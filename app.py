"""
M4A Transcriber — Desktop app entry point.

Extended with Philosophy-Based Coaching & Cognitive OS Analytics:
  - Auto-save after speaker naming dialog (no manual save button)
  - Coaching tab with RPG performance review (powered by local Ollama)
  - 8-dimension cognitive scoring (deterministic, no LLM)
  - Retro Canvas charts (radar, line chart, volatility, slope)
  - Sidebar score indicators (🟢🔴🟡) with tooltips
  - Speaker cross-reference popup
  - Retroactive speaker rename (edits .txt in place)
  - Toggle coaching mode button in options row
"""

import os
import re
import sys
import shutil
import threading
import traceback
import tkinter as tk
import warnings
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

# Ensure ffmpeg is in PATH (for Homebrew installations)
if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")

# Suppress torchcodec warnings (pyannote falls back gracefully)
warnings.filterwarnings("ignore", category=UserWarning, module="pyannote")

import keyring

from transcriber.engine import transcribe, get_audio_duration
from transcriber.cat_progress_bar import CatProgressBar
from transcriber.transcript_manager import (
    delete_transcript,
    format_duration,
    get_transcript_list,
    get_transcripts_by_speaker,
    get_transcripts_folder,
    load_coaching_file,
    load_speakers,
    load_transcript,
    rename_transcript,
    save_coaching_file,
    save_speakers,
    save_transcript,
    update_speaker_names_in_file,
    update_transcript_scores,
)
from analysis.scoring_engine import (
    DIMENSION_LABELS,
    compute_longitudinal,
    get_score_indicator,
    get_score_tooltip,
    score_transcript,
)
from analysis.coaching_generator import (
    check_ollama_available,
    generate_coaching,
    get_ollama_install_instructions,
)
from analysis.philosophy_loader import load_philosophies
from analysis.charts import CoachingCharts


# ---------------------------------------------------------------------------
# Appearance — dark retro theme
# ---------------------------------------------------------------------------

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ---------------------------------------------------------------------------
# Font — Press Start 2P (pixel / retro)
# ---------------------------------------------------------------------------

_FONT_NAME = "Press Start 2P"
_FONT_FILE = Path(__file__).parent / "assets" / "fonts" / "PressStart2P-Regular.ttf"


def _ensure_retro_font() -> str:
    """
    Install Press Start 2P to ~/Library/Fonts/ on first run so it becomes
    available to Tk on subsequent launches. Returns the family name to use;
    falls back to 'Courier' if the font is not visible to Tk this session.
    """
    dst = Path.home() / "Library" / "Fonts" / "PressStart2P-Regular.ttf"

    if _FONT_FILE.exists() and not dst.exists():
        try:
            shutil.copy2(_FONT_FILE, dst)
        except Exception:
            pass

    try:
        import tkinter.font as tkfont
        root = tk.Tk()
        root.withdraw()
        available = _FONT_NAME in tkfont.families(root)
        root.destroy()
        if available:
            return _FONT_NAME
    except Exception:
        pass

    return "Courier"


RETRO_FONT = _ensure_retro_font()

MAX_MINUTES          = 60
_KEYCHAIN_SERVICE    = "m4a-transcriber"
_KEYCHAIN_USERNAME   = "hf-token"


def _get_hf_token() -> str:
    """Read HuggingFace token: Keychain first, then HF_TOKEN env var as fallback."""
    try:
        stored = keyring.get_password(_KEYCHAIN_SERVICE, _KEYCHAIN_USERNAME)
        if stored and stored.strip():
            return stored.strip()
    except Exception:
        pass
    return (os.environ.get("HF_TOKEN") or "").strip()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

class App(ctk.CTk):

    # ------------------------------------------------------------------
    # Dark retro colour palette
    # ------------------------------------------------------------------
    COLORS = {
        "bg":         "#0D0D12",
        "panel":      "#13131A",
        "card":       "#1C1C28",
        "gold":       "#FFD700",
        "cyan":       "#00E5FF",
        "pink":       "#FF69B4",
        "green":      "#39FF14",
        "red":        "#EE4444",
        "text":       "#F0F0F0",
        "text_muted": "#66667A",
        "border":     "#2A2A3C",
    }

    _REALTIME_FACTORS = {"base": 1.5, "medium": 3.5, "large-v2": 7.0}
    _ALWAYS_SPEAKER   = "Ron"
    _SPEAKER_ICONS    = ["🧙", "🧝", "💂", "🧟", "🧌"]

    def __init__(self):
        super().__init__()
        self.title("M4A Transcriber")
        self.geometry("980x660")
        self.minsize(750, 480)
        self.configure(fg_color=self.COLORS["bg"])

        # Core state
        self._transcription:             str   = ""
        self._processing:                bool  = False
        self._current_audio_duration:    float = 0.0
        self._current_m4a_path:          str   = ""
        self._current_transcript_id:     str   = ""
        self._current_transcript_path:   str   = ""
        self._current_speaker_names:     list  = []
        self._all_transcripts:           list  = []
        self._hf_token:                  str   = _get_hf_token()
        self._language:                  str   = "en"
        self._model:                     str   = "base"
        self._speaker_history:           list  = []

        # Coaching state
        self._coaching_mode:    bool = False   # on/off toggle
        self._active_view:      str  = "transcript"  # "transcript" | "coaching"

        self._build_ui()

        if not self._hf_token:
            self._prompt_for_token()

        self._refresh_transcript_list()
        self._speaker_history = load_speakers()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """Two-column layout: sidebar (fixed) + main content (flexible)."""
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_main_content()

    def _build_sidebar(self) -> None:
        """Left panel: title, search filter, scrollable transcript list."""
        self._sidebar_frame = ctk.CTkFrame(
            self,
            fg_color=self.COLORS["panel"],
            corner_radius=0,
            width=260,
            border_width=2,
            border_color=self.COLORS["gold"],
        )
        self._sidebar_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 2))
        self._sidebar_frame.grid_columnconfigure(0, weight=1)
        self._sidebar_frame.grid_rowconfigure(2, weight=1)

        # Title
        ctk.CTkLabel(
            self._sidebar_frame,
            text="📜 Transcripts",
            font=ctk.CTkFont(family=RETRO_FONT, size=10, weight="bold"),
            text_color=self.COLORS["gold"],
            anchor="w",
        ).grid(row=0, column=0, padx=14, pady=(18, 8), sticky="ew")

        # Filter input
        self._filter_entry = ctk.CTkEntry(
            self._sidebar_frame,
            placeholder_text="🔍 Filter…",
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["card"],
            text_color=self.COLORS["text"],
            placeholder_text_color=self.COLORS["text_muted"],
            border_color=self.COLORS["border"],
            border_width=1,
            corner_radius=6,
            height=30,
        )
        self._filter_entry.grid(row=1, column=0, padx=10, pady=(0, 8), sticky="ew")
        self._filter_entry.bind("<KeyRelease>", lambda e: self._apply_filter())

        # Scrollable transcript list
        self._transcript_list_frame = ctk.CTkScrollableFrame(
            self._sidebar_frame,
            fg_color=self.COLORS["panel"],
            corner_radius=0,
            scrollbar_button_color=self.COLORS["border"],
            scrollbar_button_hover_color=self.COLORS["gold"],
        )
        self._transcript_list_frame.grid(row=2, column=0, padx=6, pady=(0, 10), sticky="nsew")
        self._transcript_list_frame.grid_columnconfigure(0, weight=1)

        self._transcript_items: list = []

    def _build_main_content(self) -> None:
        """
        Right panel layout:
          Row 0: Drop zone
          Row 1: Options row (Language · Model · Token · [COACHING MODE])
          Row 2: Tab navigation ([TRANSCRIPT] [COACHING])
          Row 3: Progress area (hidden when not processing)
          Row 4: Content switcher (transcript view OR coaching view)
        """
        self._main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._main_frame.grid(row=0, column=1, sticky="nsew")
        self._main_frame.grid_columnconfigure(0, weight=1)
        self._main_frame.grid_rowconfigure(4, weight=1)  # content area expands

        # --- Drop / file-picker zone ---
        self._drop_frame = ctk.CTkFrame(
            self._main_frame,
            fg_color=self.COLORS["panel"],
            corner_radius=10,
            border_width=2,
            border_color=self.COLORS["gold"],
        )
        self._drop_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        self._drop_frame.grid_columnconfigure(0, weight=1)
        self._drop_frame.bind("<Button-1>", lambda e: self._pick_file())
        self._drop_frame.bind("<Enter>",
            lambda e: self._drop_frame.configure(border_color=self.COLORS["cyan"],
                                                  fg_color="#1A1A26"))
        self._drop_frame.bind("<Leave>",
            lambda e: self._drop_frame.configure(border_color=self.COLORS["gold"],
                                                  fg_color=self.COLORS["panel"]))

        drop_label = ctk.CTkLabel(
            self._drop_frame,
            text="🎮 Click to select m4a file",
            font=ctk.CTkFont(family=RETRO_FONT, size=10, weight="bold"),
            cursor="hand2",
            text_color=self.COLORS["text"],
        )
        drop_label.grid(row=0, column=0, padx=30, pady=18, sticky="ew")
        drop_label.bind("<Button-1>", lambda e: self._pick_file())
        drop_label.bind("<Enter>",
            lambda e: self._drop_frame.configure(border_color=self.COLORS["cyan"],
                                                  fg_color="#1A1A26"))
        drop_label.bind("<Leave>",
            lambda e: self._drop_frame.configure(border_color=self.COLORS["gold"],
                                                  fg_color=self.COLORS["panel"]))

        # --- Options row: Language · Model · Token · Coaching Mode ---
        options_frame = ctk.CTkFrame(self._main_frame, fg_color="transparent")
        options_frame.grid(row=1, column=0, padx=20, pady=(0, 8), sticky="ew")
        options_frame.grid_columnconfigure(6, weight=1)  # spacer column

        ctk.CTkLabel(
            options_frame,
            text="Language:",
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            text_color=self.COLORS["text_muted"],
        ).grid(row=0, column=0, padx=(0, 8), sticky="w")

        self._language_selector = ctk.CTkComboBox(
            options_frame,
            values=["English", "Hebrew", "Mixed"],
            command=self._on_language_change,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["card"],
            text_color=self.COLORS["text"],
            button_color=self.COLORS["gold"],
            button_hover_color=self.COLORS["cyan"],
            border_color=self.COLORS["border"],
            dropdown_fg_color=self.COLORS["card"],
            dropdown_text_color=self.COLORS["text"],
            dropdown_hover_color=self.COLORS["border"],
            border_width=1,
            corner_radius=6,
            width=130,
            height=30,
        )
        self._language_selector.set("English")
        self._language_selector.grid(row=0, column=1, padx=(0, 18), sticky="w")

        ctk.CTkLabel(
            options_frame,
            text="Model:",
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            text_color=self.COLORS["text_muted"],
        ).grid(row=0, column=2, padx=(0, 8), sticky="w")

        self._model_selector = ctk.CTkComboBox(
            options_frame,
            values=["base (fast)", "medium", "large-v2 (accurate)"],
            command=self._on_model_change,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["card"],
            text_color=self.COLORS["text"],
            button_color=self.COLORS["gold"],
            button_hover_color=self.COLORS["cyan"],
            border_color=self.COLORS["border"],
            dropdown_fg_color=self.COLORS["card"],
            dropdown_text_color=self.COLORS["text"],
            dropdown_hover_color=self.COLORS["border"],
            border_width=1,
            corner_radius=6,
            width=160,
            height=30,
        )
        self._model_selector.set("base (fast)")
        self._model_selector.grid(row=0, column=3, sticky="w")

        # HuggingFace token button
        ctk.CTkButton(
            options_frame,
            text="🔑",
            width=34, height=30,
            font=ctk.CTkFont(size=14),
            fg_color=self.COLORS["card"],
            hover_color=self.COLORS["border"],
            text_color=self.COLORS["text_muted"],
            border_width=1,
            border_color=self.COLORS["border"],
            corner_radius=6,
            command=self._prompt_for_token,
        ).grid(row=0, column=4, padx=(14, 0), sticky="w")

        # ⚡ COACHING MODE button — glows gold when on, grey when off
        self._coaching_mode_btn = ctk.CTkButton(
            options_frame,
            text="⚡ COACHING",
            width=110, height=30,
            font=ctk.CTkFont(family=RETRO_FONT, size=7, weight="bold"),
            fg_color=self.COLORS["border"],
            hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"],
            border_width=2,
            border_color=self.COLORS["border"],
            corner_radius=6,
            command=self._toggle_coaching_mode,
        )
        self._coaching_mode_btn.grid(row=0, column=5, padx=(14, 0), sticky="w")

        # --- Tab navigation: [TRANSCRIPT] [COACHING] ---
        tab_frame = ctk.CTkFrame(self._main_frame, fg_color="transparent")
        tab_frame.grid(row=2, column=0, padx=20, pady=(0, 4), sticky="ew")

        self._tab_transcript_btn = ctk.CTkButton(
            tab_frame,
            text="[ TRANSCRIPT ]",
            width=140, height=28,
            font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
            fg_color=self.COLORS["gold"],
            hover_color="#E6C200",
            text_color="#0D0D12",
            border_width=0,
            corner_radius=4,
            command=lambda: self._show_view("transcript"),
        )
        self._tab_transcript_btn.pack(side="left", padx=(0, 4), in_=tab_frame)

        self._tab_coaching_btn = ctk.CTkButton(
            tab_frame,
            text="[ COACHING ]",
            width=130, height=28,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["border"],
            hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"],
            border_width=2,
            border_color=self.COLORS["border"],
            corner_radius=4,
            command=lambda: self._show_view("coaching"),
        )
        self._tab_coaching_btn.pack(side="left", in_=tab_frame)

        # --- Progress area ---
        self._progress_frame = ctk.CTkFrame(self._main_frame, fg_color="transparent")
        self._progress_frame.grid(row=3, column=0, padx=20, pady=(0, 4), sticky="ew")
        self._progress_frame.grid_columnconfigure(0, weight=1)

        self._progress_label = ctk.CTkLabel(
            self._progress_frame,
            text="",
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            text_color=self.COLORS["cyan"],
            anchor="w",
        )
        self._progress_label.grid(row=0, column=0, sticky="w", pady=(0, 4))

        self._progress_bar = CatProgressBar(
            self._progress_frame,
            width=600,
            height=44,
            app_bg=self.COLORS["bg"],
        )
        self._progress_bar.grid(row=1, column=0, sticky="ew")
        self._progress_frame.grid_remove()

        # --- Content switcher frame ---
        self._content_frame = ctk.CTkFrame(self._main_frame, fg_color="transparent")
        self._content_frame.grid(row=4, column=0, padx=20, pady=(0, 14), sticky="nsew")
        self._content_frame.grid_columnconfigure(0, weight=1)
        self._content_frame.grid_rowconfigure(0, weight=1)

        # Build both views inside the content switcher
        self._build_transcript_view()
        self._build_coaching_view()

        # Show transcript view by default
        self._show_view("transcript")

    def _build_transcript_view(self) -> None:
        """Transcript text area + jump-to-coaching button at bottom."""
        self._transcript_view = ctk.CTkFrame(
            self._content_frame,
            fg_color="transparent",
        )
        self._transcript_view.grid(row=0, column=0, sticky="nsew")
        self._transcript_view.grid_columnconfigure(0, weight=1)
        self._transcript_view.grid_rowconfigure(0, weight=1)

        # Text area
        text_frame = ctk.CTkFrame(
            self._transcript_view,
            fg_color=self.COLORS["card"],
            corner_radius=10,
            border_width=2,
            border_color=self.COLORS["border"],
        )
        text_frame.grid(row=0, column=0, sticky="nsew")
        text_frame.grid_columnconfigure(0, weight=1)
        text_frame.grid_rowconfigure(0, weight=1)

        self._text_box = ctk.CTkTextbox(
            text_frame,
            font=ctk.CTkFont(family="Courier", size=12),
            wrap="word",
            fg_color=self.COLORS["card"],
            text_color=self.COLORS["text"],
            border_width=0,
            corner_radius=8,
            scrollbar_button_color=self.COLORS["border"],
            scrollbar_button_hover_color=self.COLORS["gold"],
        )
        self._text_box.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

        # Bottom row: jump to coaching button
        bottom_row = ctk.CTkFrame(self._transcript_view, fg_color="transparent")
        bottom_row.grid(row=1, column=0, pady=(6, 0), sticky="ew")
        bottom_row.grid_columnconfigure(1, weight=1)

        # Rename speaker button (retroactive)
        self._rename_speaker_btn = ctk.CTkButton(
            bottom_row,
            text="✏️ Rename Speaker",
            width=150, height=30,
            font=ctk.CTkFont(family=RETRO_FONT, size=7),
            fg_color=self.COLORS["border"],
            hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"],
            border_width=1,
            border_color=self.COLORS["border"],
            corner_radius=6,
            command=self._retroactive_speaker_rename_dialog,
        )
        self._rename_speaker_btn.grid(row=0, column=0, padx=(0, 8), sticky="w")

        # Jump to coaching
        ctk.CTkButton(
            bottom_row,
            text="▼  VIEW COACHING",
            width=170, height=30,
            font=ctk.CTkFont(family=RETRO_FONT, size=7, weight="bold"),
            fg_color=self.COLORS["cyan"],
            hover_color="#00BCD4",
            text_color="#0D0D12",
            border_width=0,
            corner_radius=6,
            command=lambda: self._show_view("coaching"),
        ).grid(row=0, column=2, sticky="e")

    def _build_coaching_view(self) -> None:
        """Coaching tab: RPG summary + charts + navigation buttons."""
        self._coaching_view = ctk.CTkFrame(
            self._content_frame,
            fg_color="transparent",
        )
        self._coaching_view.grid(row=0, column=0, sticky="nsew")
        self._coaching_view.grid_columnconfigure(0, weight=1)
        self._coaching_view.grid_rowconfigure(0, weight=1)

        # Coaching text display
        coaching_text_frame = ctk.CTkFrame(
            self._coaching_view,
            fg_color=self.COLORS["card"],
            corner_radius=10,
            border_width=2,
            border_color=self.COLORS["border"],
        )
        coaching_text_frame.grid(row=0, column=0, sticky="nsew")
        coaching_text_frame.grid_columnconfigure(0, weight=1)
        coaching_text_frame.grid_rowconfigure(0, weight=1)

        self._coaching_text_box = ctk.CTkTextbox(
            coaching_text_frame,
            font=ctk.CTkFont(family="Courier", size=11),
            wrap="word",
            fg_color=self.COLORS["card"],
            text_color=self.COLORS["text"],
            border_width=0,
            corner_radius=8,
            scrollbar_button_color=self.COLORS["border"],
            scrollbar_button_hover_color=self.COLORS["gold"],
            state="disabled",
        )
        self._coaching_text_box.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

        # Charts area (hidden until data is available)
        self._charts_container = ctk.CTkFrame(
            self._coaching_view,
            fg_color=self.COLORS["panel"],
            corner_radius=8,
            border_width=2,
            border_color=self.COLORS["border"],
        )
        self._charts_container.grid(row=1, column=0, pady=(8, 0), sticky="ew")
        self._charts_container.grid_columnconfigure(0, weight=1)

        self._charts_widget = CoachingCharts(
            self._charts_container,
            font_name=RETRO_FONT,
        )
        self._charts_widget.pack(padx=4, pady=4)

        # Bottom row: jump back + re-analyse
        bottom_row = ctk.CTkFrame(self._coaching_view, fg_color="transparent")
        bottom_row.grid(row=2, column=0, pady=(6, 0), sticky="ew")
        bottom_row.grid_columnconfigure(1, weight=1)

        # Jump back to transcript
        ctk.CTkButton(
            bottom_row,
            text="▲  VIEW TRANSCRIPT",
            width=180, height=30,
            font=ctk.CTkFont(family=RETRO_FONT, size=7, weight="bold"),
            fg_color=self.COLORS["gold"],
            hover_color="#E6C200",
            text_color="#0D0D12",
            border_width=0,
            corner_radius=6,
            command=lambda: self._show_view("transcript"),
        ).grid(row=0, column=0, sticky="w")

        # Re-analyse button
        self._reanalyse_btn = ctk.CTkButton(
            bottom_row,
            text="⚡ RE-ANALYSE",
            width=140, height=30,
            font=ctk.CTkFont(family=RETRO_FONT, size=7, weight="bold"),
            fg_color=self.COLORS["border"],
            hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"],
            border_width=2,
            border_color=self.COLORS["border"],
            corner_radius=6,
            command=self._trigger_reanalyse,
        )
        self._reanalyse_btn.grid(row=0, column=2, sticky="e")

    # ------------------------------------------------------------------
    # View switching
    # ------------------------------------------------------------------

    def _show_view(self, view: str) -> None:
        """Switch between 'transcript' and 'coaching' content views."""
        self._active_view = view

        if view == "transcript":
            self._coaching_view.grid_remove()
            self._transcript_view.grid(row=0, column=0, sticky="nsew")
            # Active tab style
            self._tab_transcript_btn.configure(
                fg_color=self.COLORS["gold"], text_color="#0D0D12",
                font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
                border_width=0,
            )
            self._tab_coaching_btn.configure(
                fg_color=self.COLORS["border"], text_color=self.COLORS["text_muted"],
                font=ctk.CTkFont(family=RETRO_FONT, size=8),
                border_width=2,
            )
        else:
            self._transcript_view.grid_remove()
            self._coaching_view.grid(row=0, column=0, sticky="nsew")
            # Active tab style
            self._tab_coaching_btn.configure(
                fg_color=self.COLORS["cyan"], text_color="#0D0D12",
                font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
                border_width=0,
            )
            self._tab_transcript_btn.configure(
                fg_color=self.COLORS["border"], text_color=self.COLORS["text_muted"],
                font=ctk.CTkFont(family=RETRO_FONT, size=8),
                border_width=2,
            )

    # ------------------------------------------------------------------
    # Coaching mode toggle
    # ------------------------------------------------------------------

    def _toggle_coaching_mode(self) -> None:
        """Toggle coaching mode on/off. Updates button appearance."""
        self._coaching_mode = not self._coaching_mode

        if self._coaching_mode:
            self._coaching_mode_btn.configure(
                fg_color=self.COLORS["gold"],
                hover_color="#E6C200",
                text_color="#0D0D12",
                border_color=self.COLORS["gold"],
            )
        else:
            self._coaching_mode_btn.configure(
                fg_color=self.COLORS["border"],
                hover_color=self.COLORS["card"],
                text_color=self.COLORS["text_muted"],
                border_color=self.COLORS["border"],
            )

    # ------------------------------------------------------------------
    # File handling
    # ------------------------------------------------------------------

    def _pick_file(self) -> None:
        if self._processing:
            return
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="Select m4a file",
            filetypes=[("M4A audio", "*.m4a *.m4b"), ("All files", "*.*")],
        )
        if path:
            self._process(path)

    def _validate_file(self, path: str) -> str | None:
        p = Path(path)
        if not p.exists():   return "File not found."
        if not p.is_file():  return "Not a file."
        if p.suffix.lower() not in (".m4a", ".m4b"):
            return "Expected .m4a or .m4b file."
        return None

    # ------------------------------------------------------------------
    # Transcription
    # ------------------------------------------------------------------

    def _process(self, path: str) -> None:
        """Start transcription in background thread."""
        err = self._validate_file(path)
        if err:
            messagebox.showerror("Invalid file", err)
            return

        if not self._hf_token:
            self._prompt_for_token()
            if not self._hf_token:
                return

        hf_token = self._hf_token
        self._current_m4a_path = path
        self._processing = True

        self._text_box.delete("1.0", "end")
        self._show_progress(True)

        audio_duration = get_audio_duration(path)
        progress_cb    = self._build_progress_callback(audio_duration)

        def run():
            try:
                result, duration = transcribe(
                    path, hf_token,
                    language=self._language,
                    model=self._model,
                    progress_callback=progress_cb,
                )
                if not result or not result.strip():
                    self.after(0, lambda: self._on_done(
                        "", "Transcription completed but returned empty text. Check audio file."
                    ))
                else:
                    self.after(0, lambda: self._on_done(result, None, duration, path))
            except Exception as e:
                traceback.print_exc()
                error_msg = (
                    "Transcription failed. Check your connection and HuggingFace token. "
                    "See the terminal for details."
                )
                self.after(0, lambda: self._on_done("", error_msg))

        threading.Thread(target=run, daemon=True).start()

    def _build_progress_callback(self, audio_duration: float):
        """Return a thread-safe callback(stage, pct) that updates label + bar."""
        factor  = self._REALTIME_FACTORS.get(self._model, 1.5)
        est_sec = audio_duration * factor if audio_duration > 0 else 0

        if est_sec <= 0:       est_str = ""
        elif est_sec < 60:     est_str = f"~{int(est_sec)}s"
        else:                  est_str = f"~{int(est_sec / 60)} min"

        def callback(stage: str, pct: float) -> None:
            def update():
                label = "✅ Done!" if pct >= 1.0 else (f"{stage}  ({est_str})" if est_str else stage)
                self._progress_label.configure(text=label)
                self._progress_bar.set_progress(pct)
            self.after(0, update)

        return callback

    def _on_language_change(self, choice: str) -> None:
        self._language = {"English": "en", "Hebrew": "he", "Mixed": "mixed"}.get(choice, "en")

    def _on_model_change(self, choice: str) -> None:
        self._model = {"base (fast)": "base", "medium": "medium",
                       "large-v2 (accurate)": "large-v2"}.get(choice, "base")

    def _show_progress(self, show: bool) -> None:
        if show:
            self._progress_frame.grid()
            self._progress_label.configure(text="Processing…")
            self._progress_bar.start()
        else:
            self._progress_frame.grid_remove()
            self._progress_bar.stop()

    def _on_done(self, text: str, error: str | None,
                 duration: float = 0.0, m4a_path: str = "") -> None:
        """Called on main thread when transcription completes."""
        self._processing = False
        self._show_progress(False)

        if error:
            is_auth = (
                "authentication failed" in error.lower()
                or "401" in error
                or "unauthorized" in error.lower()
            )
            if is_auth:
                retry = messagebox.askyesno(
                    "Token Error",
                    "HuggingFace token is invalid or expired.\n\nUpdate token and retry?"
                )
                if retry:
                    updated = self._prompt_for_token()
                    if updated and self._current_m4a_path:
                        self._process(self._current_m4a_path)
            else:
                messagebox.showerror("Transcription failed", error)
            return

        self._transcription          = text
        self._current_audio_duration = duration
        self._current_m4a_path       = m4a_path

        # Speaker naming dialog → auto-save on confirm (blocks until dialog closes)
        self._show_speaker_naming_dialog()

        # Display transcript in text box
        self._text_box.delete("1.0", "end")
        self._text_box.insert("1.0", self._transcription)
        self._show_view("transcript")

    # ------------------------------------------------------------------
    # Auto-save (replaces manual save button)
    # ------------------------------------------------------------------

    def _auto_save(self, keyword: str, speaker_names: list[str]) -> None:
        """
        Save the current transcription automatically after speaker naming.

        Filename format: "{keyword} - {Speaker1}, {Speaker2}"
        If no keyword provided: uses m4a filename stem as fallback.
        If no speakers: filename is just the keyword.

        Spawns coaching analysis in background if coaching mode is on.
        """
        # Compose title
        keyword = keyword.strip()
        if not keyword:
            keyword = Path(self._current_m4a_path).stem if self._current_m4a_path else "Recording"

        # Sanitize: remove characters invalid in filenames
        keyword = re.sub(r'[<>:"/\\|?*]', "", keyword).strip()

        if speaker_names:
            names_str = ", ".join(n for n in speaker_names if n)
            title = f"{keyword} - {names_str}"
        else:
            title = keyword

        try:
            entry = save_transcript(
                transcript_text=self._transcription,
                title=title,
                audio_duration_seconds=self._current_audio_duration,
                original_m4a_path=self._current_m4a_path or None,
                speaker_names=speaker_names,
            )
        except IOError as e:
            messagebox.showerror("Save failed", str(e))
            return

        self._current_transcript_id   = entry["id"]
        self._current_transcript_path = entry["file_path"]
        self._current_speaker_names   = speaker_names

        # Persist any new speaker names
        for name in speaker_names:
            if name and name not in self._speaker_history:
                self._speaker_history.append(name)
        save_speakers(self._speaker_history)

        self._refresh_transcript_list()

        # Launch coaching analysis in background if coaching mode is on
        if self._coaching_mode:
            self._run_coaching_analysis(entry["id"], entry["file_path"])

    # ------------------------------------------------------------------
    # Coaching analysis (background thread)
    # ------------------------------------------------------------------

    def _run_coaching_analysis(
        self,
        transcript_id: str,
        transcript_path: str,
        show_pending: bool = True,
    ) -> None:
        """
        Spawn a daemon thread to: score → generate coaching → save files → update metadata.

        The transcript save is NEVER blocked by this — it has already completed.
        If any step fails, a graceful message is shown in the coaching tab.
        """
        if show_pending:
            self._set_coaching_text("⚡ Analysing…\n\nCognitive scoring in progress.")

        def run():
            try:
                content = load_transcript(transcript_path)
                if not content:
                    self.after(0, lambda: self._set_coaching_text("Analysis pending.\nCould not read transcript file."))
                    return

                # Step 1: Deterministic linguistic scoring
                score_result = score_transcript(content)
                dim_scores   = score_result["dimension_scores"]
                overall      = score_result["overall_score"]

                # Step 2: Longitudinal metrics (requires all past scores)
                all_transcripts = get_transcript_list()
                # Exclude current transcript from history (it hasn't been scored yet)
                past = [t for t in all_transcripts if t.get("id") != transcript_id]
                longitudinal = compute_longitudinal(past, overall)

                # Step 3: Merge scores for storage
                full_scores = {
                    **dim_scores,
                    "overall_score":   overall,
                    "moving_average":  longitudinal["moving_average"],
                    "volatility":      longitudinal["volatility"],
                    "slope":           longitudinal["slope"],
                    "delta":           longitudinal["delta"],
                    "phase":           longitudinal["phase"],
                    "level":           longitudinal["level"],
                    "trend":           longitudinal["trend"],
                }

                # Step 4: Persist scores to metadata
                update_transcript_scores(transcript_id, full_scores)

                # Step 5: LLM coaching narrative (only if coaching mode still on)
                if self._coaching_mode:
                    philosophers = load_philosophies()
                    coaching_text = generate_coaching(
                        transcript_text=content,
                        dimension_scores=dim_scores,
                        overall_score=overall,
                        longitudinal=longitudinal,
                        philosophers=philosophers,
                    )
                    save_coaching_file(transcript_path, coaching_text)

                    # Step 6: Update UI on main thread
                    historical = [
                        float(t["cognitive_scores"]["overall_score"])
                        for t in get_transcript_list()
                        if t.get("cognitive_scores")
                        and isinstance(t["cognitive_scores"].get("overall_score"), (int, float))
                        and t.get("id") != transcript_id
                    ]
                    historical.append(overall)

                    def on_complete():
                        # Only update coaching view if this transcript is still active
                        if self._current_transcript_id == transcript_id:
                            self._set_coaching_text(coaching_text)
                            self._charts_widget.update_data(
                                dim_scores, historical, longitudinal
                            )
                            self._reanalyse_btn.configure(
                                fg_color=self.COLORS["gold"],
                                text_color="#0D0D12",
                            )
                        self._refresh_transcript_list()

                    self.after(0, on_complete)
                else:
                    self.after(0, self._refresh_transcript_list)

            except Exception as e:
                err_msg = f"Analysis pending.\n\nError during coaching analysis:\n{str(e)[:300]}"
                self.after(0, lambda: self._set_coaching_text(err_msg))

        threading.Thread(target=run, daemon=True).start()

    def _set_coaching_text(self, text: str) -> None:
        """Thread-safe update of the coaching text box."""
        self._coaching_text_box.configure(state="normal")
        self._coaching_text_box.delete("1.0", "end")
        self._coaching_text_box.insert("1.0", text)
        self._coaching_text_box.configure(state="disabled")

    def _trigger_reanalyse(self) -> None:
        """Re-run coaching analysis on the currently loaded transcript."""
        if not self._current_transcript_id or not self._current_transcript_path:
            messagebox.showinfo("No transcript", "Load a transcript first.")
            return
        if not self._coaching_mode:
            messagebox.showinfo(
                "Coaching off",
                "Enable ⚡ COACHING in the options bar first."
            )
            return
        self._run_coaching_analysis(
            self._current_transcript_id,
            self._current_transcript_path,
            show_pending=True,
        )

    # ------------------------------------------------------------------
    # Coaching display update when loading from sidebar
    # ------------------------------------------------------------------

    def _update_coaching_display_for_transcript(self, transcript: dict) -> None:
        """Load and display coaching content when a transcript is selected."""
        file_path = transcript.get("file_path", "")
        tid       = transcript.get("id", "")

        # Load coaching file if it exists
        coaching_content = load_coaching_file(file_path) if file_path else None

        if coaching_content:
            self._set_coaching_text(coaching_content)
            # Update charts if scores are available
            scores = transcript.get("cognitive_scores")
            if scores:
                dim_scores = {k: scores[k] for k in DIMENSION_LABELS if k in scores}
                longitudinal = {
                    "moving_average": scores.get("moving_average", 3.0),
                    "volatility":     scores.get("volatility", 0.0),
                    "slope":          scores.get("slope", 0.0),
                    "delta":          scores.get("delta", 0.0),
                    "phase":          scores.get("phase", "Baseline"),
                    "level":          scores.get("level", "—"),
                    "trend":          scores.get("trend", "■ Stable"),
                }
                # Build historical series (scores older than this transcript)
                all_t = get_transcript_list()
                historical: list[float] = []
                for t in reversed(all_t):
                    cs = t.get("cognitive_scores")
                    if cs and isinstance(cs.get("overall_score"), (int, float)):
                        historical.append(float(cs["overall_score"]))
                    if t.get("id") == tid:
                        break

                self._charts_widget.update_data(dim_scores, historical, longitudinal)
                self._reanalyse_btn.configure(
                    fg_color=self.COLORS["gold"], text_color="#0D0D12"
                )
            else:
                self._charts_widget.show_no_data()
        elif not self._coaching_mode:
            self._set_coaching_text(
                "Enable ⚡ COACHING in the options bar and\n"
                "click ⚡ RE-ANALYSE to generate a review for this transcript."
            )
            self._charts_widget.show_no_data()
        else:
            self._set_coaching_text(
                "No analysis yet for this transcript.\n\n"
                "Click ⚡ RE-ANALYSE to generate a review."
            )
            self._charts_widget.show_no_data()

    # ------------------------------------------------------------------
    # Sidebar helpers
    # ------------------------------------------------------------------

    def _refresh_transcript_list(self) -> None:
        self._all_transcripts = get_transcript_list()
        self._apply_filter()

    def _apply_filter(self) -> None:
        """Re-render sidebar items filtered by current filter text."""
        for item in self._transcript_items:
            try:
                item.destroy()
            except (tk.TclError, AttributeError):
                pass
        self._transcript_items.clear()

        query   = self._filter_entry.get().strip().lower()
        visible = (
            [t for t in self._all_transcripts if query in t.get("title", "").lower()]
            if query else self._all_transcripts
        )

        if not visible:
            empty_text = "No matches." if query else "No transcripts yet.\nSave one to see it here."
            lbl = ctk.CTkLabel(
                self._transcript_list_frame,
                text=empty_text,
                font=ctk.CTkFont(family=RETRO_FONT, size=7),
                text_color=self.COLORS["text_muted"],
                justify="center",
            )
            lbl.grid(row=0, column=0, padx=10, pady=24, sticky="ew")
            self._transcript_items.append(lbl)
            return

        for idx, transcript in enumerate(visible):
            self._create_transcript_item(transcript, idx)

    def _create_transcript_item(self, transcript: dict, row: int) -> None:
        """Render a single transcript card in the sidebar with score indicator."""
        title         = transcript.get("title", "Untitled")
        duration      = format_duration(transcript.get("audio_duration_seconds", 0))
        word_count    = transcript.get("word_count", 0)
        transcript_id = transcript.get("id", "")

        # Score indicator emoji (🟢🔴🟡 or "")
        scores = transcript.get("cognitive_scores")
        delta  = scores.get("delta") if scores else None
        indicator = get_score_indicator(delta)
        title_display = f"{indicator} {title}" if indicator else title

        # Tooltip text
        tooltip = get_score_tooltip(scores) if scores else ""

        # Card frame
        card = ctk.CTkFrame(
            self._transcript_list_frame,
            fg_color=self.COLORS["card"],
            corner_radius=6,
            border_width=1,
            border_color=self.COLORS["border"],
        )
        card.grid(row=row, column=0, padx=4, pady=3, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        # Title row
        title_row = ctk.CTkFrame(card, fg_color="transparent")
        title_row.grid(row=0, column=0, padx=8, pady=(8, 3), sticky="ew")
        title_row.grid_columnconfigure(0, weight=1)

        title_lbl = ctk.CTkLabel(
            title_row,
            text=title_display,
            font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
            text_color=self.COLORS["cyan"],
            cursor="hand2",
            anchor="w",
        )
        title_lbl.grid(row=0, column=0, padx=(0, 4), sticky="ew")
        title_lbl.bind("<Button-1>", lambda e, tid=transcript_id: self._load_transcript(tid))

        # Rename button
        rename_btn = ctk.CTkButton(
            title_row,
            text="✏️",
            width=26, height=22,
            font=ctk.CTkFont(size=11),
            fg_color=self.COLORS["border"],
            hover_color=self.COLORS["cyan"],
            text_color=self.COLORS["text"],
            corner_radius=4, border_width=0,
            command=lambda tid=transcript_id, t=title: self._rename_transcript_dialog(tid, t),
        )
        rename_btn.grid(row=0, column=1, padx=(0, 2))

        # Delete button
        delete_btn = ctk.CTkButton(
            title_row,
            text="🗑️",
            width=26, height=22,
            font=ctk.CTkFont(size=11),
            fg_color=self.COLORS["border"],
            hover_color=self.COLORS["red"],
            text_color=self.COLORS["text"],
            corner_radius=4, border_width=0,
            command=lambda tid=transcript_id, t=title: self._delete_transcript_dialog(tid, t),
        )
        delete_btn.grid(row=0, column=2)

        # Meta line: duration + word count + optional score
        meta_parts = [f"⏱ {duration}", f"📝 {word_count:,} words"]
        if scores and scores.get("overall_score") is not None:
            meta_parts.append(f"★ {scores['overall_score']}")
        meta_text = "   ".join(meta_parts)

        meta_lbl = ctk.CTkLabel(
            card,
            text=meta_text,
            font=ctk.CTkFont(family=RETRO_FONT, size=7),
            text_color=self.COLORS["text_muted"],
            anchor="w",
        )
        meta_lbl.grid(row=1, column=0, padx=10, pady=(0, 8), sticky="ew")

        # Hover: highlight card border + show tooltip in title if available
        def on_enter(e, t=tooltip, lbl=title_lbl, disp=title_display):
            card.configure(border_color=self.COLORS["gold"])
            if t:
                lbl.configure(text=t, font=ctk.CTkFont(family=RETRO_FONT, size=7))

        def on_leave(e, lbl=title_lbl, disp=title_display):
            card.configure(border_color=self.COLORS["border"])
            lbl.configure(text=disp, font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"))

        for widget in (card, title_lbl, meta_lbl):
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)

        self._transcript_items.extend([card, title_row, title_lbl, rename_btn, delete_btn, meta_lbl])

    def _load_transcript(self, transcript_id: str) -> None:
        """Load a saved transcript from sidebar. Also loads its coaching data."""
        transcripts = get_transcript_list()
        transcript  = next((t for t in transcripts if t.get("id") == transcript_id), None)

        if not transcript:
            messagebox.showerror("Error", "Transcript not found.")
            return

        content = load_transcript(transcript.get("file_path"))
        if content is None:
            messagebox.showerror("Error", "Could not load transcript file.")
            return

        self._transcription          = content
        self._current_audio_duration = transcript.get("audio_duration_seconds", 0.0)
        self._current_m4a_path       = transcript.get("original_m4a_path", "")
        self._current_transcript_id  = transcript_id
        self._current_transcript_path = transcript.get("file_path", "")
        self._current_speaker_names  = transcript.get("speaker_names") or []

        self._text_box.delete("1.0", "end")
        self._text_box.insert("1.0", content)

        # Update coaching view for this transcript
        self._update_coaching_display_for_transcript(transcript)

        # Switch to transcript view
        self._show_view("transcript")

    # ------------------------------------------------------------------
    # Speaker cross-reference popup
    # ------------------------------------------------------------------

    def _show_speaker_popup(self, speaker_name: str) -> None:
        """
        Show a popup listing all transcripts featuring the clicked speaker name.
        Clicking a transcript entry loads it.
        """
        matches = get_transcripts_by_speaker(speaker_name)

        dlg = self._make_dialog(f"Transcripts with {speaker_name}", width=420, height=320)
        dlg.grid_columnconfigure(0, weight=1)
        dlg.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            dlg,
            text=f"🎭  {speaker_name}",
            font=ctk.CTkFont(family=RETRO_FONT, size=10, weight="bold"),
            text_color=self.COLORS["gold"],
        ).pack(pady=(16, 8))

        if not matches:
            ctk.CTkLabel(
                dlg,
                text="No transcripts found for this speaker.",
                font=ctk.CTkFont(family=RETRO_FONT, size=8),
                text_color=self.COLORS["text_muted"],
            ).pack(pady=20)
        else:
            scroll = ctk.CTkScrollableFrame(
                dlg,
                fg_color=self.COLORS["panel"],
                corner_radius=6,
                height=180,
            )
            scroll.pack(fill="both", expand=True, padx=16, pady=(0, 10))
            scroll.grid_columnconfigure(0, weight=1)

            for i, t in enumerate(matches):
                t_id    = t.get("id", "")
                t_title = t.get("title", "Untitled")

                def load_and_close(tid=t_id):
                    dlg.destroy()
                    self._load_transcript(tid)

                ctk.CTkButton(
                    scroll,
                    text=t_title,
                    anchor="w",
                    font=ctk.CTkFont(family=RETRO_FONT, size=8),
                    fg_color=self.COLORS["card"],
                    hover_color=self.COLORS["border"],
                    text_color=self.COLORS["cyan"],
                    corner_radius=4,
                    height=28,
                    command=load_and_close,
                ).grid(row=i, column=0, padx=4, pady=2, sticky="ew")

        ctk.CTkButton(
            dlg, text="Close", command=dlg.destroy,
            width=100, height=30,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["border"],
            hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"],
            corner_radius=6,
        ).pack(pady=(0, 14))

    # ------------------------------------------------------------------
    # Dialogs
    # ------------------------------------------------------------------

    def _make_dialog(self, title: str, width: int = 420, height: int = 180) -> ctk.CTkToplevel:
        """Create a consistently styled modal dialog."""
        dlg = ctk.CTkToplevel(self)
        dlg.title(title)
        dlg.geometry(f"{width}x{height}")
        dlg.configure(fg_color=self.COLORS["panel"])
        dlg.transient(self)
        dlg.grab_set()
        dlg.update_idletasks()
        x = (dlg.winfo_screenwidth()  // 2) - (width  // 2)
        y = (dlg.winfo_screenheight() // 2) - (height // 2)
        dlg.geometry(f"{width}x{height}+{x}+{y}")
        return dlg

    def _rename_transcript_dialog(self, transcript_id: str, current_title: str) -> None:
        dlg = self._make_dialog("Rename Transcript", width=420, height=170)

        ctk.CTkLabel(
            dlg, text="Rename transcript",
            font=ctk.CTkFont(family=RETRO_FONT, size=9, weight="bold"),
            text_color=self.COLORS["gold"],
        ).pack(pady=(22, 12))

        entry = ctk.CTkEntry(
            dlg, width=340, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["card"],
            text_color=self.COLORS["text"],
            border_color=self.COLORS["border"],
            border_width=1, corner_radius=6,
        )
        entry.insert(0, current_title)
        entry.pack(pady=(0, 14))
        entry.focus()
        entry.select_range(0, tk.END)

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack()

        def do_rename():
            new_title = entry.get().strip()
            if not new_title:
                messagebox.showwarning("Invalid title", "Title cannot be empty.")
                return
            if rename_transcript(transcript_id, new_title):
                self._refresh_transcript_list()
                dlg.destroy()
            else:
                messagebox.showerror("Error", "Failed to rename transcript.")

        ctk.CTkButton(
            btn_row, text="Rename", command=do_rename,
            width=110, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
            fg_color=self.COLORS["gold"], hover_color="#E6C200",
            text_color="#0D0D12", corner_radius=6, border_width=0,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row, text="Cancel", command=dlg.destroy,
            width=110, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["border"], hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"], corner_radius=6, border_width=0,
        ).pack(side="left")

        entry.bind("<Return>", lambda e: do_rename())

    def _delete_transcript_dialog(self, transcript_id: str, title: str) -> None:
        dlg = self._make_dialog("Delete Transcript", width=380, height=160)

        ctk.CTkLabel(
            dlg,
            text=f'Delete "{title}"?\nThis cannot be undone.',
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            text_color=self.COLORS["text"],
            justify="center",
        ).pack(pady=(24, 16))

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack()

        def do_delete():
            dlg.destroy()
            if delete_transcript(transcript_id):
                if transcript_id == self._current_transcript_id:
                    self._transcription          = ""
                    self._current_transcript_id  = ""
                    self._current_transcript_path = ""
                    self._text_box.delete("1.0", "end")
                    self._set_coaching_text("")
                    self._charts_widget.show_no_data()
                self._refresh_transcript_list()
            else:
                messagebox.showerror("Delete failed", "Could not delete transcript.")

        ctk.CTkButton(
            btn_row, text="🗑️  Delete", command=do_delete,
            width=110, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
            fg_color=self.COLORS["red"], hover_color="#CC2222",
            text_color="#FFFFFF", corner_radius=6, border_width=0,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row, text="Cancel", command=dlg.destroy,
            width=110, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["border"], hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"], corner_radius=6, border_width=0,
        ).pack(side="left")

        dlg.bind("<Escape>", lambda e: dlg.destroy())

    def _show_speaker_naming_dialog(self) -> None:
        """
        Modal dialog after transcription for:
          1. Naming a recording (keyword field: "interview", "brainstorm", etc.)
          2. Renaming speaker labels to real names

        On confirm → auto-saves transcript with composed filename.
        On skip → auto-saves with m4a filename as title.
        """
        import re as _re

        # Detect speaker labels in transcript
        raw_labels = _re.findall(r"^(Speaker \d+):", self._transcription, _re.MULTILINE)
        speakers   = sorted(set(raw_labels), key=lambda s: int(s.split()[-1]))

        # Extract first utterance per speaker for identification
        first_quotes: dict[str, str] = {}
        for line in self._transcription.splitlines():
            m = _re.match(r"^(Speaker \d+):\s*(.+)", line)
            if m:
                label, text = m.group(1), m.group(2).strip()
                if label not in first_quotes:
                    first_quotes[label] = text if len(text) <= 80 else text[:80] + "…"

        history_options = [n for n in self._speaker_history if n != self._ALWAYS_SPEAKER]
        dropdown_values = [self._ALWAYS_SPEAKER] + history_options

        # Dialog height: header + keyword row + speakers + buttons
        dlg_height = 160 + len(speakers) * 74 + 60
        dlg_height = max(dlg_height, 240)
        dlg = self._make_dialog("Name & Save", width=520, height=dlg_height)

        ctk.CTkLabel(
            dlg,
            text="Name & save recording",
            font=ctk.CTkFont(family=RETRO_FONT, size=9, weight="bold"),
            text_color=self.COLORS["gold"],
        ).pack(pady=(20, 8))

        # ── Keyword input ──
        kw_frame = ctk.CTkFrame(dlg, fg_color="transparent")
        kw_frame.pack(padx=24, fill="x", pady=(0, 10))

        ctk.CTkLabel(
            kw_frame,
            text="Type:",
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            text_color=self.COLORS["text_muted"],
            width=60,
            anchor="w",
        ).pack(side="left", padx=(0, 8))

        keyword_entry = ctk.CTkEntry(
            kw_frame,
            placeholder_text="interview, brainstorm, meeting…",
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["card"],
            text_color=self.COLORS["text"],
            placeholder_text_color=self.COLORS["text_muted"],
            border_color=self.COLORS["gold"],
            border_width=1,
            corner_radius=6,
            height=30,
        )
        keyword_entry.pack(side="left", fill="x", expand=True)
        keyword_entry.focus()

        # ── Speaker rows (if any) ──
        combos: list[tuple[str, ctk.CTkComboBox]] = []

        if speakers:
            sep = ctk.CTkFrame(dlg, fg_color=self.COLORS["border"], height=1)
            sep.pack(fill="x", padx=24, pady=(4, 8))

            rows_frame = ctk.CTkFrame(dlg, fg_color="transparent")
            rows_frame.pack(padx=24, fill="x")
            rows_frame.grid_columnconfigure(2, weight=1)

            for i, speaker in enumerate(speakers):
                icon  = self._SPEAKER_ICONS[i % len(self._SPEAKER_ICONS)]
                quote = first_quotes.get(speaker, "")
                base_row = i * 2

                ctk.CTkLabel(rows_frame, text=icon, font=ctk.CTkFont(size=18),
                             width=28, anchor="center").grid(
                    row=base_row, column=0, padx=(0, 6), pady=(6, 0), sticky="w")

                ctk.CTkLabel(rows_frame, text=speaker,
                             font=ctk.CTkFont(family=RETRO_FONT, size=8),
                             text_color=self.COLORS["text_muted"], anchor="w",
                             width=90).grid(
                    row=base_row, column=1, padx=(0, 10), pady=(6, 0), sticky="w")

                combo = ctk.CTkComboBox(
                    rows_frame,
                    values=dropdown_values,
                    font=ctk.CTkFont(family=RETRO_FONT, size=8),
                    fg_color=self.COLORS["card"],
                    text_color=self.COLORS["text"],
                    button_color=self.COLORS["gold"],
                    button_hover_color=self.COLORS["cyan"],
                    border_color=self.COLORS["border"],
                    dropdown_fg_color=self.COLORS["card"],
                    dropdown_text_color=self.COLORS["text"],
                    dropdown_hover_color=self.COLORS["border"],
                    border_width=1, corner_radius=6, height=30,
                )
                combo.set(speaker)
                combo.grid(row=base_row, column=2, pady=(6, 0), sticky="ew")
                combos.append((speaker, combo))

                if quote:
                    ctk.CTkLabel(rows_frame,
                                 text=f'"{quote}"',
                                 font=ctk.CTkFont(family="Courier", size=10),
                                 text_color=self.COLORS["text_muted"], anchor="w").grid(
                        row=base_row + 1, column=1, columnspan=2, padx=(0, 4),
                        pady=(2, 4), sticky="w")

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack(pady=(16, 0))

        def do_confirm():
            new_text  = self._transcription
            new_names: list[str] = []

            for speaker_label, combo in combos:
                chosen = combo.get().strip()
                if chosen and chosen != speaker_label:
                    new_text = new_text.replace(f"{speaker_label}:", f"{chosen}:")
                    new_names.append(chosen)
                else:
                    # Keep original label as a speaker name entry for cross-reference
                    if speaker_label not in new_names:
                        new_names.append(chosen if chosen else speaker_label)

            self._transcription = new_text
            keyword = keyword_entry.get().strip()
            dlg.destroy()
            self._auto_save(keyword, new_names)

        def do_skip():
            dlg.destroy()
            self._auto_save("", [])

        ctk.CTkButton(
            btn_row, text="✅  Save",
            command=do_confirm,
            width=130, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
            fg_color=self.COLORS["gold"], hover_color="#E6C200",
            text_color="#0D0D12", corner_radius=6, border_width=0,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row, text="Skip",
            command=do_skip,
            width=90, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["border"], hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"], corner_radius=6, border_width=0,
        ).pack(side="left")

        dlg.bind("<Escape>", lambda e: do_skip())
        dlg.wait_window()

    # ------------------------------------------------------------------
    # Retroactive speaker rename
    # ------------------------------------------------------------------

    def _retroactive_speaker_rename_dialog(self) -> None:
        """
        Allow renaming a speaker in the currently loaded transcript.
        Edits the .txt file in place and updates metadata.
        """
        if not self._current_transcript_id:
            messagebox.showinfo("No transcript loaded", "Load a transcript from the sidebar first.")
            return

        dlg = self._make_dialog("Rename Speaker in Transcript", width=460, height=210)

        ctk.CTkLabel(
            dlg, text="Rename speaker",
            font=ctk.CTkFont(family=RETRO_FONT, size=9, weight="bold"),
            text_color=self.COLORS["gold"],
        ).pack(pady=(18, 10))

        # Current name input
        row1 = ctk.CTkFrame(dlg, fg_color="transparent")
        row1.pack(padx=24, fill="x", pady=(0, 8))
        ctk.CTkLabel(row1, text="Current name:",
                     font=ctk.CTkFont(family=RETRO_FONT, size=7),
                     text_color=self.COLORS["text_muted"], width=100, anchor="w").pack(side="left")
        old_entry = ctk.CTkEntry(row1, height=28,
                                 font=ctk.CTkFont(family=RETRO_FONT, size=8),
                                 fg_color=self.COLORS["card"], text_color=self.COLORS["text"],
                                 border_color=self.COLORS["border"], border_width=1, corner_radius=6)
        old_entry.pack(side="left", fill="x", expand=True)
        old_entry.focus()

        # New name input
        row2 = ctk.CTkFrame(dlg, fg_color="transparent")
        row2.pack(padx=24, fill="x", pady=(0, 12))
        ctk.CTkLabel(row2, text="New name:",
                     font=ctk.CTkFont(family=RETRO_FONT, size=7),
                     text_color=self.COLORS["text_muted"], width=100, anchor="w").pack(side="left")
        new_entry = ctk.CTkEntry(row2, height=28,
                                 font=ctk.CTkFont(family=RETRO_FONT, size=8),
                                 fg_color=self.COLORS["card"], text_color=self.COLORS["text"],
                                 border_color=self.COLORS["border"], border_width=1, corner_radius=6)
        new_entry.pack(side="left", fill="x", expand=True)

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack()

        def do_rename():
            old = old_entry.get().strip()
            new = new_entry.get().strip()
            if not old or not new:
                messagebox.showwarning("Invalid input", "Both names must be filled in.")
                return
            if update_speaker_names_in_file(self._current_transcript_id, old, new):
                # Reload content
                content = load_transcript(self._current_transcript_path)
                if content:
                    self._transcription = content
                    self._text_box.delete("1.0", "end")
                    self._text_box.insert("1.0", content)
                self._refresh_transcript_list()
                dlg.destroy()
            else:
                messagebox.showerror("Rename failed",
                    f'Could not find "{old}" in the transcript.\n'
                    "Check the exact name as it appears in the text.")

        ctk.CTkButton(
            btn_row, text="Rename", command=do_rename,
            width=110, height=32,
            font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
            fg_color=self.COLORS["gold"], hover_color="#E6C200",
            text_color="#0D0D12", corner_radius=6, border_width=0,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row, text="Cancel", command=dlg.destroy,
            width=100, height=32,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["border"], hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"], corner_radius=6, border_width=0,
        ).pack(side="left")

        dlg.bind("<Escape>", lambda e: dlg.destroy())

    def _prompt_for_token(self) -> bool:
        """Show HuggingFace token input dialog. Persists to macOS Keychain."""
        dlg = self._make_dialog("HuggingFace Token", width=520, height=260)

        ctk.CTkLabel(
            dlg, text="🔑  HuggingFace Token",
            font=ctk.CTkFont(family=RETRO_FONT, size=10, weight="bold"),
            text_color=self.COLORS["gold"],
        ).pack(pady=(22, 8))

        ctk.CTkLabel(
            dlg,
            text=(
                "Required for speaker diarization.\n\n"
                "Get token: huggingface.co/settings/tokens\n"
                "Accept licence: huggingface.co/pyannote/speaker-diarization-community-1"
            ),
            font=ctk.CTkFont(family=RETRO_FONT, size=7),
            text_color=self.COLORS["text_muted"],
            justify="left",
            wraplength=460,
        ).pack(pady=(0, 10), padx=24, anchor="w")

        entry = ctk.CTkEntry(
            dlg, width=460, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["card"],
            text_color=self.COLORS["text"],
            border_color=self.COLORS["border"],
            border_width=1, corner_radius=6,
            placeholder_text="hf_xxxxxxxxxxxxxxxxxxxx",
        )
        entry.pack(pady=(0, 14))
        entry.focus()

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack()

        result = [False]

        def save_token():
            token = entry.get().strip()
            if not token:
                messagebox.showwarning("Invalid token", "Token cannot be empty.")
                return
            self._hf_token = token
            result[0] = True
            try:
                keyring.set_password(_KEYCHAIN_SERVICE, _KEYCHAIN_USERNAME, token)
            except Exception:
                pass
            dlg.destroy()

        ctk.CTkButton(
            btn_row, text="Save Token", command=save_token,
            width=120, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8, weight="bold"),
            fg_color=self.COLORS["gold"], hover_color="#E6C200",
            text_color="#0D0D12", corner_radius=6, border_width=0,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row, text="Cancel", command=dlg.destroy,
            width=120, height=34,
            font=ctk.CTkFont(family=RETRO_FONT, size=8),
            fg_color=self.COLORS["border"], hover_color=self.COLORS["card"],
            text_color=self.COLORS["text_muted"], corner_radius=6, border_width=0,
        ).pack(side="left")

        entry.bind("<Return>", lambda e: save_token())
        dlg.wait_window()
        return result[0]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
