#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV=~/.venvs/beat_tool

command -v python3 >/dev/null 2>&1 || { echo "Instalando python3..."; sudo apt-get install -y python3 python3-venv; }
command -v ffmpeg >/dev/null 2>&1 || { echo "Instalando ffmpeg..."; sudo apt-get install -y ffmpeg; }

if [ ! -d "$VENV" ]; then
  echo "Primera ejecucion: creando entorno virtual en $VENV ..."
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install --quiet --upgrade pip
  if command -v nvidia-smi >/dev/null 2>&1; then
    echo "GPU NVIDIA detectada: instalando PyTorch con CUDA (descarga grande, una sola vez)"
    "$VENV/bin/pip" install --quiet torch
  else
    echo "Sin GPU: instalando PyTorch CPU"
    "$VENV/bin/pip" install --quiet torch --index-url https://download.pytorch.org/whl/cpu
  fi
  echo "Instalando Demucs (modelo de separacion)..."
  "$VENV/bin/pip" install --quiet -r "$DIR/requirements.txt"
  echo "Listo. La primera separacion descargara el modelo htdemucs (~80 MB)."
fi

exec "$VENV/bin/python" "$DIR/beat_tool.py" "$@"
