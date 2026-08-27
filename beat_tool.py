#!/usr/bin/env python3
"""beat_tool.py - Clean beats from songs: remove vocals, split stems,
boost the bass, normalize, change pitch/tempo and convert format.

It first asks for the source: a URL (YouTube, etc.) that gets downloaded
with yt-dlp to ./downloads/, or music files you already have. Then:

Source menu:
  [1] Download from URL (YouTube, etc.)
  [2] I already have the music files
  [3] Rename files
  [4] Exit

Operations menu:
  [1] Instrumental (remove vocals)
  [2] Acapella (vocals only)
  [3] 4 stems (vocals, drums, bass, other)
  [4] Bass boost
  [5] Normalize volume (-14 LUFS)
  [6] Change pitch
  [7] Change tempo
  [8] Convert format (wav/mp3/flac)
  [9] Exit

Usage: python beat_tool.py [file-or-folder-or-URL...]
Output goes to <source>/beats/.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXTS = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wma", ".webm"}
MODEL = "htdemucs"
CODECS = {
    "wav": ["-c:a", "pcm_s16le"],
    "mp3": ["-c:a", "libmp3lame", "-b:a", "320k"],
    "flac": ["-c:a", "flac"],
}


def run(cmd):
    subprocess.run(cmd, check=True)


def collect(paths):
    files = []
    for p in paths:
        p = Path(p).expanduser()
        if p.is_file() and p.suffix.lower() in EXTS:
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(
                f for f in p.rglob("*")
                if f.suffix.lower() in EXTS and f.parent.name != "beats"
            ))
    return files


def ask_paths():
    return [input("File or folder (Enter = current folder): ").strip() or "."]


def ask_source():
    while True:
        print("\nSource:")
        print("[1] Download from URL (YouTube, etc.)")
        print("[2] I already have the music files")
        print("[3] Rename files")
        print("[4] Exit")
        choice = input("Source [2]: ").strip() or "2"
        if choice == "1":
            sources = download_urls()
            if sources:
                return sources
            continue
        if choice == "3":
            rename_files(ask_paths())
            continue
        if choice == "4":
            return None
        return ask_paths()


def download_urls(urls=None):
    if urls is None:
        raw = input("URLs (comma or space separated): ").strip()
        urls = [u for u in re.split(r"[\s,]+", raw) if u]
    if not urls:
        print("No URLs given.")
        return []
    out_dir = Path("downloads")
    out_dir.mkdir(exist_ok=True)
    paths = []
    for url in urls:
        print(f"Downloading: {url} ...")
        try:
            p = subprocess.run(
                [sys.executable, "-m", "yt_dlp", "--no-playlist", "-x",
                 "-o", str(out_dir / "%(title)s.%(ext)s"),
                 "--print", "after_move:filepath", url],
                capture_output=True, text=True)
        except FileNotFoundError:
            print("yt-dlp is not installed; run './run.sh' again to install it.")
            return paths
        if p.returncode != 0:
            print(f"  Error downloading {url}")
            continue
        lines = [l for l in p.stdout.splitlines() if l.strip()]
        if lines:
            paths.append(Path(lines[-1].strip()))
    print(f"Downloaded {len(paths)} file(s) to {out_dir}/")
    return paths


def resolve_args():
    sources = []
    for a in sys.argv[1:]:
        if a.startswith(("http://", "https://")):
            sources += download_urls([a])
        else:
            sources.append(Path(a).expanduser())
    return sources


def natural_key(name):
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r"(\d+)", str(name))]


def rename_files(paths):
    files = []
    for p in paths:
        p = Path(p).expanduser()
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files.extend(sorted([f for f in p.iterdir() if f.is_file()], key=natural_key))
    if not files:
        print("No files found.")
        return

    base = input("Base name (Enter = song): ").strip() or "song"
    scheme = input("[1] name_001 name_002 ...  [2] name_A name_B ...  (Enter = 1): ").strip() or "1"

    for i, src in enumerate(files, 1):
        if scheme == "2":
            tag, n = "", i
            while n:
                n, rem = divmod(n - 1, 26)
                tag = chr(65 + rem) + tag
        else:
            tag = f"{i:03d}"
        dst = src.with_name(f"{base}_{tag}{src.suffix}")
        src.rename(dst)
        print(f"{src.name} -> {dst.name}")

    print(f"\nDone: {len(files)} file(s) renamed.")


def ask_number(prompt, default, cast, valid=None):
    text = input(f"{prompt} (Enter = {default}): ").strip()
    try:
        value = cast(text)
    except ValueError:
        return default
    if valid and not valid(value):
        return default
    return value


def ask_format():
    fmt = input("Output format [wav/mp3/flac] (Enter = wav): ").strip().lower()
    return fmt if fmt in CODECS else "wav"


def has_ffmpeg_filter(name):
    out = subprocess.run(
        ["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True
    ).stdout
    return f" {name} " in out


def separate(src, tmp, stems4):
    cmd = [sys.executable, "-m", "demucs", "-n", MODEL, "-o", str(tmp), str(src)]
    if not stems4:
        cmd.append("--two-stems=vocals")
    run(cmd)
    base = tmp / MODEL / src.stem
    names = ("vocals", "drums", "bass", "other") if stems4 else ("vocals", "no_vocals")
    return {n: base / f"{n}.wav" for n in names}


def mix_instrumental(stems, tmp):
    dst = tmp / "instrumental.wav"
    run(["ffmpeg", "-y", "-loglevel", "error",
         "-i", str(stems["drums"]), "-i", str(stems["bass"]), "-i", str(stems["other"]),
         "-filter_complex", "amix=inputs=3:normalize=0", "-c:a", "pcm_s16le", str(dst)])
    return dst


def atempo_chain(factor):
    parts = []
    while factor > 2.0:
        parts.append("atempo=2.0")
        factor /= 2.0
    while factor < 0.5:
        parts.append("atempo=0.5")
        factor /= 0.5
    parts.append(f"atempo={factor:.6f}")
    return parts


def filter_chain(cfg):
    chain = []
    if cfg["tempo"] != 1.0:
        chain += atempo_chain(cfg["tempo"])
    if cfg["pitch"]:
        ratio = 2 ** (cfg["pitch"] / 12)
        if cfg["rubberband"]:
            chain.append(f"rubberband=pitch={ratio:.6f}")
        else:
            chain.append(f"asetrate=44100*{ratio:.6f},aresample=44100,atempo={1 / ratio:.6f}")
    if cfg["bass"]:
        chain.append(f"bass=g={cfg['bass']}:f=100")
    if cfg["norm"]:
        chain.append("loudnorm=I=-14:TP=-1.5:LRA=11")
    return chain


def fx_suffix(cfg):
    s = ""
    if cfg["bass"]:
        s += f"_bass{cfg['bass']:+g}"
    if cfg["norm"]:
        s += "_norm"
    if cfg["pitch"]:
        s += f"_pitch{cfg['pitch']:+d}"
    if cfg["tempo"] != 1.0:
        s += f"_tempo{cfg['tempo']:g}"
    return s


def export(src, dst, chain, fmt):
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
    if chain:
        cmd += ["-af", ",".join(chain)]
    cmd += CODECS[fmt] + [str(dst)]
    run(cmd)


def process_song(src, cfg):
    tmp = Path(tempfile.mkdtemp())
    outputs = []
    try:
        suffix = fx_suffix(cfg)
        targets = []

        if cfg["stems4"] or cfg["instrumental"] or cfg["acapella"]:
            stems = separate(src, tmp, cfg["stems4"])
            if cfg["instrumental"]:
                stem = stems["no_vocals"] if not cfg["stems4"] else mix_instrumental(stems, tmp)
                targets.append((f"{src.stem}_instrumental{suffix}", stem, True))
            if cfg["acapella"]:
                targets.append((f"{src.stem}_acapella{suffix}", stems["vocals"], True))
            if cfg["stems4"]:
                for name in ("vocals", "drums", "bass", "other"):
                    targets.append((f"{src.stem}_{name}", stems[name], False))
        else:
            targets.append((f"{src.stem}{suffix}", src, True))

        for name, stem, apply_fx in targets:
            if not stem.exists():
                continue
            dst = src.parent / "beats" / f"{name}.{cfg['fmt']}"
            export(stem, dst, filter_chain(cfg) if apply_fx else None, cfg["fmt"])
            outputs.append(dst)
    except subprocess.CalledProcessError as e:
        print(f"  Error processing {src.name}: {e}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return outputs


def process(paths, cfg):
    files = collect(paths)
    if not files:
        print("No audio files found.")
        return

    all_out = []
    for src in files:
        print(f"Processing: {src.name} ...")
        all_out += process_song(src, cfg)

    if not all_out:
        print("No output files generated.")
        return

    by_folder = {}
    for dst in all_out:
        by_folder.setdefault(dst.parent, []).append(dst)

    print(f"\nDone: {len(files)} song(s) -> {len(all_out)} file(s)")
    for folder, items in by_folder.items():
        print(f"Folder: {folder}/")
        for dst in items:
            print(f"  {dst.name}    {dst.stat().st_size / 1e6:.1f} MB")


def choose_options():
    print("\n[1] Instrumental (remove vocals)")
    print("[2] Acapella (vocals only)")
    print("[3] 4 stems (vocals, drums, bass, other)")
    print("[4] Bass boost")
    print("[5] Normalize volume (-14 LUFS)")
    print("[6] Change pitch (semitones)")
    print("[7] Change tempo")
    print("[8] Convert format (wav/mp3/flac)")
    print("[9] Exit")
    choice = input("Options (e.g. 1,4,5  or  '1 4 5') [1]: ").strip() or "1"
    nums = {int(t) for t in re.findall(r"\d+", choice)}
    return None if 9 in nums else nums


def setup_cfg(nums):
    cfg = {"instrumental": 1 in nums, "acapella": 2 in nums, "stems4": 3 in nums,
           "bass": 0, "norm": False, "pitch": 0, "tempo": 1.0}
    if 4 in nums:
        cfg["bass"] = ask_number("Bass boost in dB", 6, float)
    if 5 in nums:
        cfg["norm"] = True
    if 6 in nums:
        cfg["pitch"] = ask_number("Semitones (negative = lower, 0 = none)", 0, int,
                                  valid=lambda v: -12 <= v <= 12)
        cfg["rubberband"] = has_ffmpeg_filter("rubberband")
    if 7 in nums:
        cfg["tempo"] = ask_number("Tempo factor (1.25 = 25%% faster)", 1.0, float,
                                  valid=lambda v: 0.25 <= v <= 4.0)
    if not any((cfg["instrumental"], cfg["acapella"], cfg["stems4"], 4 in nums,
                5 in nums, 6 in nums, 7 in nums)):
        print("No operations selected (format conversion only).")
    cfg["fmt"] = ask_format()
    return cfg


def process_menu(sources):
    while True:
        nums = choose_options()
        if nums is None:
            break
        cfg = setup_cfg(nums)
        process(sources, cfg)


def main():
    if sys.argv[1:]:
        process_menu(resolve_args())
        return
    sources = ask_source()
    if sources:
        process_menu(sources)


if __name__ == "__main__":
    main()
