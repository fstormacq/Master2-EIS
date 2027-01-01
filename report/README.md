# report

Final report of the project. **Current state: draft**, the open points are marked `[TODO: …]` in the text.

| File | Content |
|---|---|
| [`report.md`](report.md) | Source of the report (Pandoc Markdown) |
| [`report.pdf`](report.pdf) | Generated from `report.md`, never edited by hand |
| [`figures/`](figures/) | Simplified conceptual schema and logo. The two other figures of the report come from `02-access-analysis/` |

Command, from anywhere in the repository:

```bash
./tools/report/build_report.sh           # report/report.pdf
```

Only Docker is needed: the script runs Pandoc and LuaLaTeX in the official Pandoc image, pinned by digest, so every machine (Linux, macOS, Windows with WSL) uses the same versions. The first run downloads the image. Two runs give the same PDF, byte for byte.

The figures are committed, so this is enough to build the report. To draw the simplified conceptual schema again (needs [uv](https://docs.astral.sh/uv/), like the other Python scripts of the repository):

```bash
uv run tools/report/simplified_cs.py     # report/figures/simplified_cs.png
```
