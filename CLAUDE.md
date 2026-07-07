# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A local CLI tool that converts **PDF and DOCX** files to Markdown. PDF uses [marker-pdf](https://github.com/VikParuchuri/marker) (deep-learning: Surya for layout, Nougat for equations); DOCX uses a lightweight `mammoth` (docx→HTML) + `markdownify` (HTML→md) path with no ML models. Supports text, tables, extracted images, and LaTeX formulas. README is in Spanish; code/docstrings are in English.

Note: marker itself *can* open docx, but only by routing docx→HTML→PDF (weasyprint)→ML pipeline — heavy and requires uninstalled native deps. We deliberately bypass that and convert docx directly.

## Setup & running

```bash
python -m venv venv
venv\Scripts\activate          # Windows
pip install -e .
```

Requires Python ≥3.10. `marker-pdf` downloads ~1-2GB of models on first run. For GPU acceleration: `pip install torch --index-url https://download.pytorch.org/whl/cu121`.

Run via the installed entry point or directly as a module:

```bash
files-to-md convert document.pdf   [-o OUTPUT_DIR] [--no-images] [--max-pages N] [--langs "en,es"]
files-to-md convert document.docx  [-o OUTPUT_DIR] [--no-images]   # --max-pages/--langs ignored for docx
files-to-md batch ./doc_folder -o ./output [--recursive]           # converts all .pdf and .docx
files-to-md info      # shows Python/marker-pdf/torch(CUDA)/rich/mammoth versions
```

Self-check for the docx path (no framework, no sample file — crafts a `.docx` in a temp dir):

```bash
python test_docx.py    # needs mammoth + markdownify; prints OK
```

There is no linter or build step configured; `test_docx.py` is the only test.

## Architecture

Everything lives in `files_to_md/`:

- **`converter.py`** — conversion engines plus routing.
  - `convert_file()` dispatches by extension: `.docx` → `convert_docx`, everything else → `convert_pdf`. **The CLI always calls `convert_file`, never the specific converters.**
  - `find_documents(root, recursive)` returns sorted `.pdf`/`.docx` under a dir (case-insensitive suffix match via `SUPPORTED_EXTS`). Used by both the CLI `batch` loop and `convert_directory`.
  - `convert_pdf()` lazily imports `marker` (so `info`/help work without marker/torch installed), builds a `PdfConverter`, and extracts `(markdown_text, fmt, images)` via `text_from_rendered`.
  - `convert_docx()` lazily imports `mammoth`+`markdownify`: `mammoth.convert_to_html()` → `markdownify(..., heading_style="ATX")`. An optional `mammoth.images.img_element` handler collects embedded images and rewrites `<img src>` to relative paths; with `--no-images` they stay inline as base64.
  - `_post_process_markdown()` (shared by both) collapses excess blank lines, normalizes `\(...\)`/`\[...\]` to `$...$`/`$$...$$`, and strips page-break markers.
  - Every converter returns a result dict (`success`, `markdown_path`, `images_dir`, `image_count`, `error`) rather than raising — callers branch on `result["success"]`.
- **`cli.py`** — Click group (`convert`, `batch`, `info`) with Rich output. `batch` mirrors input dir structure into the output dir when `--recursive`.
- **`__init__.py`** — just `__version__`.

Output convention: `document.{pdf,docx}` → `document.md` + `document_images/` in the target output dir (input dir by default for `convert`, `./output` for `batch`).
