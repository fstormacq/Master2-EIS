#!/usr/bin/env bash
# Build report/report.pdf from report/report.md, inside Docker: Pandoc and
# LuaLaTeX do not have to be installed (Linux, macOS and Windows/WSL, x86_64 and ARM).
#
# Usage (from anywhere): tools/report/build_report.sh
# The first run downloads the image. Two runs give the same file, byte for byte.
#
# Written with Claude Opus 5.6 (AI-generated), 30.12.2026.

set -euo pipefail

# Official Pandoc image (Pandoc 3.14, TeX Live). The digest pins the exact image
# for x86_64 and ARM; the default (Alpine) variant only exists for x86_64.
IMAGE="pandoc/latex:3.14-ubuntu@sha256:c5c67780fcdd47551fbad99d450140efc6eb638535cc1ccad76ac2a1b33d106a"
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

# 1. Figures stay where they are in the text.
# 2. No date and no random identifier in the PDF, so that it only changes with its source.
HEADER='\usepackage{float}\floatplacement{figure}{H}\pdfvariable suppressoptionalinfo 608'

if ! command -v docker >/dev/null 2>&1; then
  echo "error: docker not found. Install Docker Desktop (macOS/Windows) or Docker Engine (Linux)." >&2
  exit 1
fi

# Run as the host user, so that report.pdf is not owned by root on Linux. The whole
# repository is mounted, because the report uses a figure of 02-access-analysis/.
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$REPO_ROOT:/repo" -w /repo/report \
  "$IMAGE" report.md -o report.pdf --pdf-engine=lualatex \
  -V geometry:margin=2.5cm -V header-includes="$HEADER"

echo "written: report/report.pdf"
