# M4A Transcriber

macOS desktop app with retro gaming UI that transcribes m4a voice recordings with speaker labels (Speaker 1, Speaker 2, etc.). Features automatic transcript cleaning, history sidebar, and persistent storage.

## Features

- 🎮 **Retro gaming UI** - Beige/colorful design with animated purple cat progress bar
- 🎤 **Speaker diarization** - Automatically labels speakers (Speaker 1, Speaker 2, etc.)
- 📜 **Transcript history** - Left sidebar shows all saved transcripts with metadata
- ✏️ **Rename transcripts** - Edit titles directly from the sidebar
- 🧹 **Auto-cleaning** - Removes duplicates, fillers, fixes formatting automatically
- 💾 **Persistent storage** - Transcripts saved to `~/Documents/m4a-transcripts/`
- ⏱️ **Metadata tracking** - Word count and audio duration for each transcript
- 🔑 **In-app token input** - Enter HuggingFace token via dialog (no env var needed)

## Prerequisites

### 1. ffmpeg

```bash
brew install ffmpeg
```

### 2. Hugging Face Token (for speaker diarization)

1. Create an account at [huggingface.co](https://huggingface.co)
2. Create a token at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens) (read access)
3. Accept the user agreement for [pyannote/speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1)
4. Enter token when prompted in the app, or set `HF_TOKEN` environment variable

## Installation

```bash
cd m4a-transcriber
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run

### Option 1: Terminal (recommended)

```bash
cd m4a-transcriber
source venv/bin/activate
python app.py
```

The app will prompt for your HuggingFace token if not set in environment.

### Option 2: Launch script

```bash
./launch_app.sh
```

Or double-click `launch_app.sh` in Finder.

### Option 3: Create macOS App bundle

```bash
./create_app.sh
```

Creates `M4A Transcriber.app` on Desktop. Double-click to launch.

### Option 4: Using Automator (advanced)

To create a proper `.app` bundle you can add to Applications:

1. Install py2app:
```bash
pip install py2app
```

2. Create a setup.py:
```python
from setuptools import setup

APP = ['app.py']
DATA_FILES = []
OPTIONS = {
    'argv_emulation': True,
    'packages': ['customtkinter', 'whisperx', 'transcriber'],
}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
```

3. Build the app:
```bash
python setup.py py2app
```

4. The app will be in `dist/M4A Transcriber.app` - drag it to Applications folder

## Usage

1. **Launch app** - Run via terminal, script, or app bundle
2. **Enter token** - If prompted, enter your HuggingFace token
3. **Select file** - Click "Click to select m4a file" and choose your audio
4. **Wait for processing** - Purple cat animates while transcribing (first run downloads models)
5. **View transcript** - Text appears in main area with speaker labels
6. **Save** - Click "Save as .txt" to save (defaults to transcripts folder)
7. **Access history** - Left sidebar shows all saved transcripts
8. **Load old transcript** - Click any transcript in sidebar to open it
9. **Rename** - Click ✏️ button on any transcript to rename it

## Transcript Storage

- **Location**: `~/Documents/m4a-transcripts/` (auto-created)
- **Format**: Plain `.txt` files with speaker labels
- **Metadata**: JSON file tracks word count, duration, timestamps
- **Cleaning**: Automatic removal of duplicates, fillers, formatting fixes
