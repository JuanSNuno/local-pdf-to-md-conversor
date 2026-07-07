"""
Core conversion engine.
PDF → Markdown via marker-pdf (deep-learning layout/OCR).
DOCX → Markdown via mammoth (docx → HTML) + markdownify (HTML → Markdown).
Both support tables, images, and formulas.
"""

import os
import re
import shutil
import base64
from pathlib import Path
from typing import Optional

from rich.console import Console

console = Console()

SUPPORTED_EXTS = (".pdf", ".docx")


def find_documents(root, recursive: bool = False) -> list:
    """Return sorted supported documents under root (case-insensitive extension)."""
    root = Path(root)
    globber = root.rglob if recursive else root.glob
    return sorted(p for p in globber("*") if p.suffix.lower() in SUPPORTED_EXTS)


def convert_file(
    input_path: str,
    output_dir: str,
    extract_images: bool = True,
    max_pages: Optional[int] = None,
    langs: Optional[str] = None,
) -> dict:
    """Dispatch to the right converter based on file extension.

    max_pages/langs only apply to PDFs (OCR-specific) and are ignored for DOCX.
    """
    if Path(input_path).suffix.lower() == ".docx":
        return convert_docx(input_path, output_dir, extract_images=extract_images)
    return convert_pdf(
        input_path, output_dir,
        extract_images=extract_images, max_pages=max_pages, langs=langs,
    )


def convert_pdf(
    input_path: str,
    output_dir: str,
    extract_images: bool = True,
    max_pages: Optional[int] = None,
    langs: Optional[str] = None,
) -> dict:
    """
    Convert a single PDF file to Markdown.

    Args:
        input_path: Path to the PDF file.
        output_dir: Directory where the output will be saved.
        extract_images: Whether to extract and save images as separate files.
        max_pages: Maximum number of pages to convert (None = all pages).
        langs: Comma-separated language codes for OCR (e.g., "en,es").

    Returns:
        dict with keys: 'markdown_path', 'images_dir', 'image_count', 'success', 'error'
    """
    input_path = Path(input_path).resolve()
    output_dir = Path(output_dir).resolve()

    if not input_path.exists():
        return {"success": False, "error": f"File not found: {input_path}"}

    if not input_path.suffix.lower() == ".pdf":
        return {"success": False, "error": f"Not a PDF file: {input_path}"}

    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)

    # Derive output names from the PDF filename
    stem = input_path.stem
    md_path = output_dir / f"{stem}.md"
    images_dir = output_dir / f"{stem}_images"

    try:
        # Import marker components
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict
        from marker.output import text_from_rendered

        console.print(f"  [dim]Loading models...[/dim]")

        # Create converter with model artifacts
        artifact_dict = create_model_dict()
        converter = PdfConverter(artifact_dict=artifact_dict)

        console.print(f"  [dim]Converting...[/dim]")

        # Perform conversion
        rendered = converter(str(input_path))
        # text_from_rendered returns (text, format_extension, images_dict)
        markdown_text, fmt, images = text_from_rendered(rendered)

        image_count = 0

        # Handle images
        if extract_images and images and isinstance(images, dict):
            images_dir.mkdir(parents=True, exist_ok=True)

            for img_name, img_data in images.items():
                img_path = images_dir / img_name
                try:
                    if hasattr(img_data, "save"):
                        # PIL Image
                        img_data.save(str(img_path))
                    elif isinstance(img_data, bytes):
                        img_path.write_bytes(img_data)
                    elif isinstance(img_data, str):
                        # Could be base64 encoded
                        img_bytes = base64.b64decode(img_data)
                        img_path.write_bytes(img_bytes)
                    image_count += 1
                except Exception as img_err:
                    console.print(f"  [yellow]Warning: could not save image {img_name}: {img_err}[/yellow]")

            # Update image references in markdown to use relative paths
            for img_name in images.keys():
                relative_img_path = f"{stem}_images/{img_name}"
                # Common patterns marker uses for image references
                markdown_text = markdown_text.replace(
                    f"![](images/{img_name})", f"![]({relative_img_path})"
                )
                markdown_text = markdown_text.replace(
                    f"![]({img_name})", f"![]({relative_img_path})"
                )

        # Post-process markdown for better quality
        markdown_text = _post_process_markdown(markdown_text)

        # Write the markdown file
        md_path.write_text(markdown_text, encoding="utf-8")

        return {
            "success": True,
            "markdown_path": str(md_path),
            "images_dir": str(images_dir) if image_count > 0 else None,
            "image_count": image_count,
            "error": None,
        }

    except ImportError as e:
        return {
            "success": False,
            "error": (
                f"Missing dependency: {e}\n"
                "Run: pip install marker-pdf"
            ),
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Conversion failed: {type(e).__name__}: {e}",
        }


def convert_docx(
    input_path: str,
    output_dir: str,
    extract_images: bool = True,
) -> dict:
    """
    Convert a single .docx file to Markdown via mammoth + markdownify.

    Args:
        input_path: Path to the .docx file.
        output_dir: Directory where the output will be saved.
        extract_images: Save embedded images to <stem>_images/ and reference
            them by relative path. If False, images are inlined as base64.

    Returns:
        dict with keys: 'markdown_path', 'images_dir', 'image_count', 'success', 'error'
    """
    input_path = Path(input_path).resolve()
    output_dir = Path(output_dir).resolve()

    if not input_path.exists():
        return {"success": False, "error": f"File not found: {input_path}"}

    if input_path.suffix.lower() != ".docx":
        return {"success": False, "error": f"Not a .docx file: {input_path} (legacy .doc is not supported)"}

    output_dir.mkdir(parents=True, exist_ok=True)

    stem = input_path.stem
    md_path = output_dir / f"{stem}.md"
    images_dir = output_dir / f"{stem}_images"

    try:
        import mammoth
        from markdownify import markdownify

        console.print(f"  [dim]Reading docx...[/dim]")

        saved_images = []  # list of (name, bytes)

        options = {}
        if extract_images:
            counter = {"n": 0}

            def _handle_image(image):
                counter["n"] += 1
                ext = (image.content_type or "image/png").split("/")[-1]
                name = f"image_{counter['n']:03d}.{ext}"
                with image.open() as f:
                    saved_images.append((name, f.read()))
                return {"src": f"{stem}_images/{name}"}

            options["convert_image"] = mammoth.images.img_element(_handle_image)
        # ponytail: with --no-images, mammoth's default inlines images as base64 data URIs.
        # Fine for the opt-in flag; add a "drop images" handler if base64 blobs become a problem.

        with input_path.open("rb") as docx_file:
            result = mammoth.convert_to_html(docx_file, **options)

        markdown_text = markdownify(result.value, heading_style="ATX")
        markdown_text = _post_process_markdown(markdown_text)

        if saved_images:
            images_dir.mkdir(parents=True, exist_ok=True)
            for name, data in saved_images:
                (images_dir / name).write_bytes(data)

        md_path.write_text(markdown_text, encoding="utf-8")

        return {
            "success": True,
            "markdown_path": str(md_path),
            "images_dir": str(images_dir) if saved_images else None,
            "image_count": len(saved_images),
            "error": None,
        }

    except ImportError as e:
        return {
            "success": False,
            "error": f"Missing dependency: {e}\nRun: pip install mammoth markdownify",
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Conversion failed: {type(e).__name__}: {e}",
        }


def convert_directory(
    input_dir: str,
    output_dir: str,
    extract_images: bool = True,
    max_pages: Optional[int] = None,
    langs: Optional[str] = None,
    recursive: bool = False,
) -> list[dict]:
    """
    Convert all supported documents (.pdf, .docx) in a directory to Markdown.

    Args:
        input_dir: Directory containing documents.
        output_dir: Directory where outputs will be saved.
        extract_images: Whether to extract and save images.
        max_pages: Maximum pages per PDF.
        langs: Language codes for OCR.
        recursive: Whether to search subdirectories.

    Returns:
        List of result dicts from convert_file.
    """
    input_dir = Path(input_dir).resolve()
    output_dir = Path(output_dir).resolve()

    if not input_dir.exists():
        return [{"success": False, "error": f"Directory not found: {input_dir}"}]

    doc_files = find_documents(input_dir, recursive=recursive)

    if not doc_files:
        return [{"success": False, "error": f"No supported documents found in: {input_dir}"}]

    results = []
    for doc_file in doc_files:
        # Preserve directory structure in output
        if recursive:
            relative = doc_file.parent.relative_to(input_dir)
            file_output_dir = output_dir / relative
        else:
            file_output_dir = output_dir

        result = convert_file(
            str(doc_file),
            str(file_output_dir),
            extract_images=extract_images,
            max_pages=max_pages,
            langs=langs,
        )
        result["source_file"] = str(doc_file)
        results.append(result)

    return results


def _post_process_markdown(text: str) -> str:
    """
    Post-process converted markdown for improved readability.
    - Normalize whitespace
    - Clean up formula formatting
    - Fix table alignment
    """
    # Remove excessive blank lines (more than 2 consecutive)
    text = re.sub(r"\n{4,}", "\n\n\n", text)

    # Ensure LaTeX formulas are properly wrapped
    # Inline math: $...$ (already standard)
    # Display math: $$...$$ (already standard)
    # But sometimes marker outputs \( \) or \[ \] — convert to $/$$ 
    text = re.sub(r"\\\((.*?)\\\)", r"$\1$", text)
    text = re.sub(r"\\\[(.*?)\\\]", r"$$\1$$", text, flags=re.DOTALL)

    # Clean up any stray page break markers
    text = re.sub(r"-{3,}\s*page\s*\d+\s*-{3,}", "\n---\n", text, flags=re.IGNORECASE)

    # Ensure file ends with a newline
    if not text.endswith("\n"):
        text += "\n"

    return text
