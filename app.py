"""
M4A Transcriber - Desktop app entry point.

macOS app: drag-and-drop zone or file picker for m4a, displays transcription
with speaker labels, single save opportunity.
"""

import os
import sys
import threading
import tkinter as tk
import warnings
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

# Ensure ffmpeg is in PATH (for Homebrew installations)
if "/opt/homebrew/bin" not in os.environ.get("PATH", ""):
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")

# Suppress torchcodec warnings (it's just a warning, pyannote falls back gracefully)
warnings.filterwarnings("ignore", category=UserWarning, module="pyannote")

from transcriber.engine import transcribe
from transcriber.cat_progress_bar import CatProgressBar
from transcriber.transcript_manager import (
    get_transcripts_folder,
    save_transcript,
    format_duration,
    get_transcript_list,
    load_transcript,
    rename_transcript,
)


# --- Theme --- Retro Gaming Style
ctk.set_appearance_mode("light")  # Light mode for beige background
# Custom retro gaming color theme
ctk.set_default_color_theme("blue")  # We'll override colors manually

# Max recording length (minutes) - warn if exceeded
MAX_MINUTES = 60


def _get_hf_token() -> str:
    """Read Hugging Face token from env."""
    return (os.environ.get("HF_TOKEN") or "").strip()


class App(ctk.CTk):
    # Retro gaming color palette
    COLORS = {
        "bg": "#F5E6D3",  # Beige/cream
        "panel": "#E8D5B7",  # Lighter beige
        "accent_cyan": "#00CED1",  # Cyan
        "accent_pink": "#FF69B4",  # Pink
        "accent_yellow": "#FFD700",  # Gold
        "accent_green": "#32CD32",  # Lime green
        "text": "#2C2C2C",  # Dark gray
        "border": "#D4C4A8",  # Beige border
    }
    
    def __init__(self):
        super().__init__()
        self.title("🎮 M4A TRANSCRIBER 🎮")
        self.geometry("950x600")  # Wider to accommodate sidebar
        self.minsize(700, 400)
        
        # Set retro gaming background
        self.configure(fg_color=self.COLORS["bg"])

        self._transcription: str = ""
        self._processing = False
        self._current_audio_duration: float = 0.0
        self._current_m4a_path: str = ""
        self._hf_token: str = _get_hf_token()  # Store token in instance
        self._language: str = "en"  # Default language: English
        self._model: str = "base"  # Model size: base (fast), medium, large-v2 (accurate)

        self._build_ui()
        
        # Check for token on startup, prompt if missing
        if not self._hf_token:
            self._prompt_for_token()
        
        # Initialize transcript list
        self._refresh_transcript_list()

    def _build_ui(self) -> None:
        """Build main layout: sidebar + main content area."""
        # Two-column layout: sidebar (fixed) + main content (flexible)
        self.grid_columnconfigure(0, weight=0)  # Sidebar - fixed width
        self.grid_columnconfigure(1, weight=1)   # Main content - flexible
        self.grid_rowconfigure(0, weight=1)
        
        # Build sidebar
        self._build_sidebar()
        
        # Build main content area
        self._build_main_content()
    
    def _build_sidebar(self) -> None:
        """Build left sidebar with transcript list."""
        # Sidebar frame
        sidebar_width = 250
        self._sidebar_frame = ctk.CTkFrame(
            self,
            fg_color=self.COLORS["panel"],
            corner_radius=0,
            width=sidebar_width,
            border_width=2,
            border_color=self.COLORS["accent_cyan"]
        )
        self._sidebar_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 2))
        self._sidebar_frame.grid_columnconfigure(0, weight=1)
        self._sidebar_frame.grid_rowconfigure(1, weight=1)  # Transcript list area
        
        # Sidebar title
        sidebar_title = ctk.CTkLabel(
            self._sidebar_frame,
            text="📜 TRANSCRIPTS 📜",
            font=ctk.CTkFont(family="Courier", size=14, weight="bold"),
            text_color=self.COLORS["text"],
        )
        sidebar_title.grid(row=0, column=0, padx=10, pady=(15, 10), sticky="ew")
        
        # Scrollable transcript list frame
        self._transcript_list_frame = ctk.CTkScrollableFrame(
            self._sidebar_frame,
            fg_color=self.COLORS["bg"],
            corner_radius=4,
        )
        self._transcript_list_frame.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self._transcript_list_frame.grid_columnconfigure(0, weight=1)
        
        # Store transcript items for later updates
        self._transcript_items = []
    
    def _build_main_content(self) -> None:
        """Build main content area: drop zone, progress, text area, save button."""
        # Main content frame
        self._main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._main_frame.grid(row=0, column=1, sticky="nsew", padx=(0, 0))
        self._main_frame.grid_columnconfigure(0, weight=1)
        self._main_frame.grid_rowconfigure(3, weight=1)

        # --- Drop zone (click to browse) - Retro gaming style ---
        self._drop_frame = ctk.CTkFrame(
            self._main_frame, 
            fg_color=self.COLORS["panel"], 
            corner_radius=8,
            border_width=3,
            border_color=self.COLORS["accent_cyan"]
        )
        self._drop_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        self._drop_frame.grid_columnconfigure(0, weight=1)
        self._drop_frame.bind("<Button-1>", lambda e: self._pick_file())
        self._drop_frame.bind("<Enter>", lambda e: self._drop_frame.configure(
            border_color=self.COLORS["accent_pink"],
            fg_color="#F0DCC0"
        ))
        self._drop_frame.bind("<Leave>", lambda e: self._drop_frame.configure(
            border_color=self.COLORS["accent_cyan"],
            fg_color=self.COLORS["panel"]
        ))

        label = ctk.CTkLabel(
            self._drop_frame,
            text="🎮 Click to select m4a file 🎮",
            font=ctk.CTkFont(family="Courier", size=16, weight="bold"),
            cursor="hand2",
            text_color=self.COLORS["text"],
        )
        label.grid(row=0, column=0, padx=30, pady=20, sticky="ew")
        label.bind("<Button-1>", lambda e: self._pick_file())

        # --- Options: Language + Model ---
        options_frame = ctk.CTkFrame(
            self._main_frame,
            fg_color="transparent"
        )
        options_frame.grid(row=1, column=0, padx=20, pady=(0, 10), sticky="ew")
        options_frame.grid_columnconfigure(4, weight=1)
        
        language_label = ctk.CTkLabel(
            options_frame,
            text="Language:",
            font=ctk.CTkFont(family="Courier", size=12, weight="bold"),
            text_color=self.COLORS["text"],
        )
        language_label.grid(row=0, column=0, padx=(0, 10), sticky="w")
        
        self._language_selector = ctk.CTkComboBox(
            options_frame,
            values=["English", "Hebrew", "Mixed"],
            command=self._on_language_change,
            font=ctk.CTkFont(family="Courier", size=12),
            fg_color=self.COLORS["panel"],
            button_color=self.COLORS["accent_cyan"],
            button_hover_color=self.COLORS["accent_pink"],
            border_color=self.COLORS["border"],
            border_width=2,
            corner_radius=6,
            width=120,
        )
        self._language_selector.set("English")  # Default
        self._language_selector.grid(row=0, column=1, padx=(0, 20), sticky="w")
        
        model_label = ctk.CTkLabel(
            options_frame,
            text="Model:",
            font=ctk.CTkFont(family="Courier", size=12, weight="bold"),
            text_color=self.COLORS["text"],
        )
        model_label.grid(row=0, column=2, padx=(0, 10), sticky="w")
        
        self._model_selector = ctk.CTkComboBox(
            options_frame,
            values=["base (fast)", "medium", "large-v2 (accurate)"],
            command=self._on_model_change,
            font=ctk.CTkFont(family="Courier", size=12),
            fg_color=self.COLORS["panel"],
            button_color=self.COLORS["accent_cyan"],
            button_hover_color=self.COLORS["accent_pink"],
            border_color=self.COLORS["border"],
            border_width=2,
            corner_radius=6,
            width=150,
        )
        self._model_selector.set("base (fast)")  # Default
        self._model_selector.grid(row=0, column=3, sticky="w")

        # --- Progress ---
        self._progress_frame = ctk.CTkFrame(self._main_frame, fg_color="transparent")
        self._progress_frame.grid(row=2, column=0, padx=20, pady=5, sticky="ew")
        self._progress_frame.grid_columnconfigure(0, weight=1)

        self._progress_label = ctk.CTkLabel(
            self._progress_frame, 
            text="", 
            font=ctk.CTkFont(family="Courier", size=12, weight="bold"), 
            text_color=self.COLORS["accent_pink"]
        )
        self._progress_label.grid(row=0, column=0, sticky="w")

        # Custom cat progress bar
        self._progress_bar = CatProgressBar(self._progress_frame, width=600, height=50)
        self._progress_bar.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        self._progress_frame.grid_remove()

        # --- Text area - Retro gaming style ---
        self._text_frame = ctk.CTkFrame(
            self._main_frame, 
            fg_color=self.COLORS["panel"],
            corner_radius=8,
            border_width=2,
            border_color=self.COLORS["border"]
        )
        self._text_frame.grid(row=3, column=0, padx=20, pady=10, sticky="nsew")
        self._text_frame.grid_columnconfigure(0, weight=1)
        self._text_frame.grid_rowconfigure(0, weight=1)

        self._text_box = ctk.CTkTextbox(
            self._text_frame,
            font=ctk.CTkFont(family="Courier", size=12),
            wrap="word",
            fg_color="#FFFFFF",
            text_color=self.COLORS["text"],
            border_width=2,
            border_color=self.COLORS["accent_green"],
            corner_radius=4,
        )
        self._text_box.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

        # --- Save button - Retro gaming chunky style ---
        self._save_btn = ctk.CTkButton(
            self._main_frame,
            text="💾 SAVE AS .TXT 💾",
            command=self._save,
            state="disabled",
            width=180,
            height=40,
            font=ctk.CTkFont(family="Courier", size=14, weight="bold"),
            fg_color=self.COLORS["accent_yellow"],
            hover_color="#FFC700",
            text_color="#2C2C2C",
            border_width=3,
            border_color=self.COLORS["accent_pink"],
            corner_radius=8,
        )
        self._save_btn.grid(row=3, column=0, pady=(0, 20))

    def _pick_file(self) -> None:
        """Open file dialog for m4a selection."""
        if self._processing:
            return
        path = filedialog.askopenfilename(
            title="Select m4a file",
            filetypes=[("M4A audio", "*.m4a *.m4b"), ("All files", "*.*")],
        )
        if path:
            self._process(path)

    def _validate_file(self, path: str) -> str | None:
        """Return error message if file is invalid, else None."""
        p = Path(path)
        if not p.exists():
            return "File not found."
        if not p.is_file():
            return "Not a file."
        if p.suffix.lower() not in (".m4a", ".m4b"):
            return "Expected .m4a or .m4b file."
        return None

    def _process(self, path: str) -> None:
        """Start transcription in background thread."""
        err = self._validate_file(path)
        if err:
            messagebox.showerror("Invalid file", err)
            return

        # Use stored token or prompt for it
        if not self._hf_token:
            self._prompt_for_token()
            if not self._hf_token:
                return  # User cancelled
        
        hf_token = self._hf_token

        self._processing = True
        self._save_btn.configure(
            state="disabled",
            fg_color="#CCCCCC",  # Gray when disabled
            hover_color="#CCCCCC",
            border_color="#999999"
        )
        self._text_box.delete("1.0", "end")
        self._show_progress(True)

        def run():
            try:
                result, duration = transcribe(path, hf_token, language=self._language, model=self._model)
                if not result or not result.strip():
                    self.after(0, lambda: self._on_done("", "Transcription completed but returned empty text. Check audio file."))
                else:
                    self.after(0, lambda: self._on_done(result, None, duration, path))
            except Exception as e:
                import traceback
                error_msg = f"{str(e)}\n\n{traceback.format_exc()}"
                self.after(0, lambda: self._on_done("", error_msg))

        threading.Thread(target=run, daemon=True).start()

    def _on_language_change(self, choice: str) -> None:
        """Handle language selector change."""
        language_map = {
            "English": "en",
            "Hebrew": "he",
            "Mixed": "mixed"
        }
        self._language = language_map.get(choice, "en")

    def _on_model_change(self, choice: str) -> None:
        """Handle model selector change."""
        model_map = {
            "base (fast)": "base",
            "medium": "medium",
            "large-v2 (accurate)": "large-v2"
        }
        self._model = model_map.get(choice, "base")

    def _show_progress(self, show: bool) -> None:
        if show:
            self._progress_frame.grid()
            self._progress_label.configure(
                text="🎮 Processing... 🎮",
                text_color=self.COLORS["accent_pink"]
            )
            self._progress_bar.start()
        else:
            self._progress_frame.grid_remove()
            self._progress_bar.stop()

    def _on_done(self, text: str, error: str | None, duration: float = 0.0, m4a_path: str = "") -> None:
        """Called from main thread when transcription finishes."""
        self._processing = False
        self._show_progress(False)

        if error:
            messagebox.showerror("Transcription failed", error)
            return

        self._transcription = text
        self._current_audio_duration = duration
        self._current_m4a_path = m4a_path
        self._text_box.delete("1.0", "end")
        self._text_box.insert("1.0", text)
        self._save_btn.configure(
            state="normal",
            fg_color=self.COLORS["accent_yellow"],
            hover_color="#FFC700",
            border_color=self.COLORS["accent_pink"]
        )

    def _save(self) -> None:
        """Open Save As dialog and write transcription to chosen path."""
        if not self._transcription or not self._transcription.strip():
            messagebox.showwarning("Nothing to save", "No transcription text available to save.")
            return
        
        # Default to transcripts folder
        transcripts_folder = get_transcripts_folder()
        initial_dir = str(transcripts_folder)
        
        path = filedialog.asksaveasfilename(
            title="Save transcription",
            defaultextension=".txt",
            initialdir=initial_dir,
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        
        try:
            # Write file
            with open(path, "w", encoding="utf-8") as f:
                f.write(self._transcription)
            
            # Extract title from filename
            title = Path(path).stem
            
            # Save metadata
            save_transcript(
                transcript_text=self._transcription,
                title=title,
                audio_duration_seconds=self._current_audio_duration,
                original_m4a_path=self._current_m4a_path if self._current_m4a_path else None
            )
            
            # Refresh sidebar
            self._refresh_transcript_list()
            
            messagebox.showinfo("Saved", f"Saved to {path}")
        except OSError as e:
            messagebox.showerror("Save failed", str(e))
    
    def _refresh_transcript_list(self) -> None:
        """Refresh the transcript list in sidebar."""
        # Clear existing items
        for item in self._transcript_items:
            try:
                item.destroy()
            except (tk.TclError, AttributeError):
                # Widget already destroyed or invalid
                pass
        self._transcript_items.clear()
        
        # Load transcripts
        transcripts = get_transcript_list()
        
        if not transcripts:
            # Empty state
            empty_label = ctk.CTkLabel(
                self._transcript_list_frame,
                text="No transcripts yet.\nSave one to see it here!",
                font=ctk.CTkFont(family="Courier", size=11),
                text_color=self.COLORS["text"],
                justify="center"
            )
            empty_label.grid(row=0, column=0, padx=10, pady=20, sticky="ew")
            self._transcript_items.append(empty_label)
            return
        
        # Create transcript items
        for idx, transcript in enumerate(transcripts):
            self._create_transcript_item(transcript, idx)
    
    def _create_transcript_item(self, transcript: dict, row: int) -> None:
        """Create a transcript list item widget."""
        title = transcript.get("title", "Untitled")
        duration = format_duration(transcript.get("audio_duration_seconds", 0))
        word_count = transcript.get("word_count", 0)
        transcript_id = transcript.get("id", "")
        
        # Item frame
        item_frame = ctk.CTkFrame(
            self._transcript_list_frame,
            fg_color=self.COLORS["panel"],
            corner_radius=4,
            border_width=1,
            border_color=self.COLORS["border"]
        )
        item_frame.grid(row=row, column=0, padx=5, pady=3, sticky="ew")
        item_frame.grid_columnconfigure(0, weight=1)
        
        # Title row with rename button
        title_row = ctk.CTkFrame(item_frame, fg_color="transparent")
        title_row.grid(row=0, column=0, padx=4, pady=(6, 2), sticky="ew")
        title_row.grid_columnconfigure(0, weight=1)
        
        # Title (clickable)
        title_label = ctk.CTkLabel(
            title_row,
            text=title,
            font=ctk.CTkFont(family="Courier", size=11, weight="bold"),
            text_color=self.COLORS["accent_cyan"],
            cursor="hand2",
            anchor="w"
        )
        title_label.grid(row=0, column=0, padx=4, sticky="ew")
        title_label.bind("<Button-1>", lambda e, tid=transcript_id: self._load_transcript(tid))
        
        # Rename button
        rename_btn = ctk.CTkButton(
            title_row,
            text="✏️",
            width=25,
            height=20,
            font=ctk.CTkFont(size=10),
            fg_color=self.COLORS["accent_pink"],
            hover_color="#FF1493",
            text_color="#FFFFFF",
            corner_radius=3,
            command=lambda tid=transcript_id, old_title=title: self._rename_transcript_dialog(tid, old_title)
        )
        rename_btn.grid(row=0, column=1, padx=2)
        
        # Duration and word count
        info_text = f"⏱ {duration}  📝 {word_count:,} words"
        info_label = ctk.CTkLabel(
            item_frame,
            text=info_text,
            font=ctk.CTkFont(family="Courier", size=9),
            text_color=self.COLORS["text"],
            anchor="w"
        )
        info_label.grid(row=1, column=0, padx=8, pady=(0, 6), sticky="ew")
        
        # Hover effect
        def on_enter(e):
            item_frame.configure(border_color=self.COLORS["accent_pink"])
        def on_leave(e):
            item_frame.configure(border_color=self.COLORS["border"])
        
        item_frame.bind("<Enter>", on_enter)
        item_frame.bind("<Leave>", on_leave)
        title_label.bind("<Enter>", on_enter)
        title_label.bind("<Leave>", on_leave)
        
        self._transcript_items.append(item_frame)
        self._transcript_items.append(title_row)
        self._transcript_items.append(title_label)
        self._transcript_items.append(rename_btn)
        self._transcript_items.append(info_label)
    
    def _load_transcript(self, transcript_id: str) -> None:
        """Load a transcript from the list into the text area."""
        transcripts = get_transcript_list()
        
        # Find transcript by ID
        transcript = None
        for t in transcripts:
            if t.get("id") == transcript_id:
                transcript = t
                break
        
        if not transcript:
            messagebox.showerror("Error", "Transcript not found.")
            return
        
        # Load transcript content
        file_path = transcript.get("file_path")
        content = load_transcript(file_path)
        
        if content is None:
            messagebox.showerror("Error", f"Could not load transcript file: {file_path}")
            return
        
        # Replace text area content
        self._transcription = content
        self._text_box.delete("1.0", "end")
        self._text_box.insert("1.0", content)
        
        # Update save button (enable, show it's an existing transcript)
        self._save_btn.configure(
            state="normal",
            fg_color=self.COLORS["accent_yellow"],
            hover_color="#FFC700",
            border_color=self.COLORS["accent_pink"]
        )
        
        # Store current transcript info (for potential re-save)
        self._current_audio_duration = transcript.get("audio_duration_seconds", 0.0)
        self._current_m4a_path = transcript.get("original_m4a_path", "")
    
    def _rename_transcript_dialog(self, transcript_id: str, current_title: str) -> None:
        """Show rename dialog for a transcript."""
        # Create dialog window
        dialog = ctk.CTkToplevel(self)
        dialog.title("Rename Transcript")
        dialog.geometry("400x150")
        dialog.configure(fg_color=self.COLORS["bg"])
        dialog.transient(self)
        dialog.grab_set()
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (400 // 2)
        y = (dialog.winfo_screenheight() // 2) - (150 // 2)
        dialog.geometry(f"400x150+{x}+{y}")
        
        # Label
        label = ctk.CTkLabel(
            dialog,
            text="Enter new title:",
            font=ctk.CTkFont(family="Courier", size=12),
            text_color=self.COLORS["text"]
        )
        label.pack(pady=(20, 10))
        
        # Input field
        entry = ctk.CTkEntry(
            dialog,
            width=300,
            font=ctk.CTkFont(family="Courier", size=12),
            fg_color="#FFFFFF",
            text_color=self.COLORS["text"]
        )
        entry.insert(0, current_title)
        entry.pack(pady=10)
        entry.focus()
        entry.select_range(0, tk.END)
        
        # Buttons frame
        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(pady=10)
        
        def do_rename():
            new_title = entry.get().strip()
            if not new_title:
                messagebox.showwarning("Invalid title", "Title cannot be empty.")
                return
            
            if rename_transcript(transcript_id, new_title):
                self._refresh_transcript_list()
                dialog.destroy()
            else:
                messagebox.showerror("Error", "Failed to rename transcript.")
        
        def cancel():
            dialog.destroy()
        
        # Rename button
        rename_btn = ctk.CTkButton(
            btn_frame,
            text="Rename",
            command=do_rename,
            fg_color=self.COLORS["accent_yellow"],
            hover_color="#FFC700",
            text_color="#2C2C2C",
            width=100
        )
        rename_btn.pack(side="left", padx=5)
        
        # Cancel button
        cancel_btn = ctk.CTkButton(
            btn_frame,
            text="Cancel",
            command=cancel,
            fg_color="#CCCCCC",
            hover_color="#BBBBBB",
            text_color="#2C2C2C",
            width=100
        )
        cancel_btn.pack(side="left", padx=5)
        
        # Enter key to rename
        entry.bind("<Return>", lambda e: do_rename())
    
    def _prompt_for_token(self) -> None:
        """Show dialog to input HuggingFace token."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("HuggingFace Token Required")
        dialog.geometry("550x250")
        dialog.configure(fg_color=self.COLORS["bg"])
        dialog.transient(self)
        dialog.grab_set()
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (550 // 2)
        y = (dialog.winfo_screenheight() // 2) - (250 // 2)
        dialog.geometry(f"550x250+{x}+{y}")
        
        # Title
        title_label = ctk.CTkLabel(
            dialog,
            text="🔑 HuggingFace Token Required",
            font=ctk.CTkFont(family="Courier", size=16, weight="bold"),
            text_color=self.COLORS["text"]
        )
        title_label.pack(pady=(20, 10))
        
        # Instructions
        instructions = (
            "Enter your HuggingFace token to enable speaker diarization.\n\n"
            "Get a token: https://huggingface.co/settings/tokens\n"
            "Accept license: https://huggingface.co/pyannote/speaker-diarization-community-1"
        )
        info_label = ctk.CTkLabel(
            dialog,
            text=instructions,
            font=ctk.CTkFont(family="Courier", size=10),
            text_color=self.COLORS["text"],
            justify="left",
            wraplength=500
        )
        info_label.pack(pady=10, padx=20)
        
        # Token input
        entry = ctk.CTkEntry(
            dialog,
            width=500,
            height=35,
            font=ctk.CTkFont(family="Courier", size=11),
            fg_color="#FFFFFF",
            text_color=self.COLORS["text"],
            placeholder_text="hf_xxxxxxxxxxxxxxxxxxxx"
        )
        entry.pack(pady=10)
        entry.focus()
        
        # Buttons frame
        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(pady=10)
        
        def save_token():
            token = entry.get().strip()
            if not token:
                messagebox.showwarning("Invalid token", "Token cannot be empty.")
                return
            
            self._hf_token = token
            dialog.destroy()
        
        def cancel():
            dialog.destroy()
        
        # Save button
        save_btn = ctk.CTkButton(
            btn_frame,
            text="Save Token",
            command=save_token,
            fg_color=self.COLORS["accent_yellow"],
            hover_color="#FFC700",
            text_color="#2C2C2C",
            width=120
        )
        save_btn.pack(side="left", padx=5)
        
        # Cancel button
        cancel_btn = ctk.CTkButton(
            btn_frame,
            text="Cancel",
            command=cancel,
            fg_color="#CCCCCC",
            hover_color="#BBBBBB",
            text_color="#2C2C2C",
            width=120
        )
        cancel_btn.pack(side="left", padx=5)
        
        # Enter key to save
        entry.bind("<Return>", lambda e: save_token())
        
        # Wait for dialog to close
        dialog.wait_window()


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
