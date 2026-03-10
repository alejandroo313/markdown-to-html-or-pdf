#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="${1:-$PWD}"
IMAGE_NAME="notas-pandoc:latest"

if [[ ! -d "$TARGET_DIR" ]]; then
  echo "Error: '$TARGET_DIR' no es un directorio válido"
  exit 1
fi

docker build -t "$IMAGE_NAME" /home/alejandroo313/dev/code/impresion-apuntes/printing-app

docker run --rm -it \
  -p 8000:8000 \
  -v "$TARGET_DIR":/work \
  "$IMAGE_NAME"
