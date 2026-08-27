# Beat Tool

A single-file Python CLI tool to **clean beats**: remove the vocals from a song and keep a clean instrumental, extract acapellas, split stems, boost the bass, normalize the volume, change pitch/tempo and convert format. Everything from a menu, processing **multiple files at once** (a whole folder or single files).

Built on **Demucs** (Meta AI, the best open-source stem separator) + **ffmpeg** for post-processing (bass boost, loudnorm, pitch/tempo, conversion) and **yt-dlp** to download songs straight from a URL (YouTube, etc.).

## Requirements

- **Linux or WSL** (Windows native: see [Other platforms](#other-platforms))
- **Python 3.10+** and `python3-venv` (Debian/Ubuntu: `sudo apt install python3-venv`)
- **ffmpeg** (the script installs it automatically if missing)
- Internet on the **first run only** (downloads PyTorch, Demucs and the `htdemucs` model ~80 MB)
- NVIDIA GPU optional: detected automatically (`nvidia-smi`) and CUDA is used. Without a GPU it works, but separation is 5-10x slower than real time.

## Quick start (Linux / WSL)

```bash
cd beat_extractor
chmod +x run.sh
./run.sh
```

The first run creates a shared virtual environment at `~/.venvs/beat_tool` (not inside the project) and installs the dependencies. Every run after that starts instantly.

> Tip: pass a folder directly — `./run.sh /path/to/music` — and the tool goes straight to work. You can also **drag & drop** a file or folder onto the terminal to paste its path.

## How to use it

The tool first asks for the **source**, then shows a menu every time you run it:

```
Source:
[1] Download from URL (YouTube, etc.)
[2] I already have the music files
[3] Rename files
[4] Exit
Source [2]:
```

### Source

- **1 — URL**: paste one or more links (comma or space separated). The audio is downloaded with `yt-dlp` into `./downloads/` (best quality, extracted with ffmpeg), and everything in that folder is then processed. The output ends up in `./downloads/beats/`.
- **2 — Local files** (default): the classic flow, you drop a file or folder (or type a path).
- **3 — Rename files**: renames files in **natural order** (`tema2` before `tema10`) keeping a clean sortable sequence, only top-level files (subfolders ignored, extension preserved — the audio is never touched). You choose a base name (Enter = `song`) and a scheme:
  - `1` → `name_001`, `name_002`, `name_003`, ...
  - `2` → `name_A`, `name_B`, ..., `name_Z`, `name_AA`, ...

  Every rename is shown as it happens, and the tool returns to this menu so you can then process them.

Then the operations menu appears:

```
[1] Instrumental (remove vocals)
[2] Acapella (vocals only)
[3] 4 stems (vocals, drums, bass, other)
[4] Bass boost
[5] Normalize volume (-14 LUFS)
[6] Change pitch (semitones)
[7] Change tempo
[8] Convert format (wav/mp3/flac)
[9] Exit
Options (e.g. 1,4,5  or  '1 4 5') [1]:
```

You can pick **several operations at once**, separated by comma or space. For example `1,4,5` = remove vocals + bass boost + normalize, all in a single pass per song.

### Options

- **1 — Instrumental**: separates vocals vs instrumental (Demucs 2 stems) and keeps the clean beat.
- **2 — Acapella**: same separation, keeps only the vocals.
- **3 — 4 stems**: outputs `vocals`, `drums`, `bass` and `other` separately (Demucs 4 stems). If you also chose Instrumental, it is rebuilt by mixing drums+bass+other in the same pass.
- **4 — Bass boost**: shelving filter at 100 Hz, asks how many dB (Enter = +6).
- **5 — Normalize**: loudnorm EBU R128 to **-14 LUFS** (YouTube/Spotify standard), true peak limited to -1.5 dBTP (prevents clipping after the boost).
- **6 — Change pitch**: semitones, without changing tempo (the `rubberband` filter; if your ffmpeg lacks it, it falls back to asetrate+atempo). Negative = lower.
- **7 — Change tempo**: a factor like `1.25` (+25%) or `0.8` (-20%), without changing pitch.
- **8 — Convert format**: wav (lossless) / mp3 320k / flac. As the only option, it just converts.

It always asks the output format at the end: `wav` (default), `mp3` or `flac`.

### Flow

1. Pick a source: a URL to download, or your local files (Enter = local).
2. Pick options (Enter = option 1).
3. Answer the sub-questions (dB, semitones, etc.; Enter = default).
4. If you chose local files, type a file or folder path (or drag & drop). Enter = current folder.
5. Each song is processed **once** (Demucs separates, ffmpeg chains bass -> loudnorm -> pitch/tempo -> format) and a summary is shown.

## Command-line usage

```
python beat_tool.py [file-or-folder-or-URL...]
```

- With no arguments: it asks for the source (URL or local path; drag & drop works).
- With arguments, you can pass folders, individual files, or even URLs (each URL gets downloaded first): `./run.sh folder1 song.mp3 https://youtu.be/xyz`
- Folders are scanned **recursively**; audio inside a `beats/` folder is **skipped** so outputs are never reprocessed.

## Output

- Results are written to a **`beats/`** subfolder next to each source (`/path/to/music/beats/`), never in place.
- Filenames carry per-operation prefixes. Example with options `1,4,5` on `song.mp3`:
  - `song_instrumental_bass+6_norm.wav`
  - `song_acapella_bass+6_norm.wav` (if you also picked 2)
- With 4 stems: `song_vocals.wav`, `song_drums.wav`, `song_bass.wav`, `song_other.wav`.
- Re-running overwrites previous results (idempotent by design).

## Supported input formats

`.mp3` `.wav` `.flac` `.m4a` `.aac` `.ogg` `.opus` `.wma` `.webm`

## Troubleshooting

| Problem | Solution |
| --- | --- |
| `python3: command not found` | `sudo apt install python3 python3-venv` |
| `ffmpeg: command not found` | `run.sh` installs it with `sudo apt install ffmpeg` |
| `yt-dlp is not installed` | Run `./run.sh` again; it installs the dependencies |
| Download fails | Check the URL and your internet connection; some sites need cookies/login |
| Separation takes too long | Normal on CPU (5-10x real time). An NVIDIA GPU makes it near real time |
| No output files | Check the audio extension and that `beats/` doesn't already contain the result |
| Distorted sound with bass boost | Combine option 5 (Normalize) with 4: loudnorm fixes the clipping |
| Error while separating | Check disk space and internet (the first time downloads the ~80 MB model) |

## Other platforms (macOS / Windows)

The launcher is Linux/WSL-focused, but the script is pure Python + ffmpeg:

```bash
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate          # Windows
pip install torch                 # pip already bundles CUDA on Windows; auto on macOS
pip install -r requirements.txt
python beat_tool.py
```

## Notes

- The daily path is picking options and dropping a folder: everything else is an Enter-default question.
- No tests exist; after any change, verify manually with `./run.sh <file>`.
- UI strings are in English.
