# AGENTS.md

Test commands:
- `./run.sh` (interactive menu)
- `./run.sh /path/to/audio.mp3` (uses the path as source without asking)

Rules:
- UI strings in English; code without comments.
- Keep the project style: small functions, Enter defaults, output in `<source>/beats/`.
- First the tool asks for the source: a URL (yt-dlp -> `./downloads/`) or local files.
- Don't add dependencies to `requirements.txt` without a reason (Demucs + ffmpeg + yt-dlp cover everything).
- `run.sh` installs ffmpeg and PyTorch (CPU or CUDA depending on `nvidia-smi`) in `~/.venvs/beat_tool`.
- The pipeline is chained in a single ffmpeg pass: bass -> loudnorm -> pitch/tempo -> format.
