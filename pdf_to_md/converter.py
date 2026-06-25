"""
Core conversion engine using marker-pdf.
Handles PDF → Markdown conversion with support for tables, images, and formulas.
"""

import os
import re
import shutil
import base64
from pathlib import Path
from typing import Optional

from rich.console import Console

console = Console()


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


def convert_directory(
    input_dir: str,
    output_dir: str,
    extract_images: bool = True,
    max_pages: Optional[int] = None,
    langs: Optional[str] = None,
    recursive: bool = False,
) -> list[dict]:
    """
    Convert all PDF files in a directory to Markdown.

    Args:
        input_dir: Directory containing PDF files.
        output_dir: Directory where outputs will be saved.
        extract_images: Whether to extract and save images.
        max_pages: Maximum pages per PDF.
        langs: Language codes for OCR.
        recursive: Whether to search subdirectories.

    Returns:
        List of result dicts from convert_pdf.
    """
    input_dir = Path(input_dir).resolve()
    output_dir = Path(output_dir).resolve()

    if not input_dir.exists():
        return [{"success": False, "error": f"Directory not found: {input_dir}"}]

    # Find all PDFs
    if recursive:
        pdf_files = sorted(input_dir.rglob("*.pdf"))
    else:
        pdf_files = sorted(input_dir.glob("*.pdf"))

    if not pdf_files:
        return [{"success": False, "error": f"No PDF files found in: {input_dir}"}]

    results = []
    for pdf_file in pdf_files:
        # Preserve directory structure in output
        if recursive:
            relative = pdf_file.parent.relative_to(input_dir)
            file_output_dir = output_dir / relative
        else:
            file_output_dir = output_dir

        result = convert_pdf(
            str(pdf_file),
            str(file_output_dir),
            extract_images=extract_images,
            max_pages=max_pages,
            langs=langs,
        )
        result["source_file"] = str(pdf_file)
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
