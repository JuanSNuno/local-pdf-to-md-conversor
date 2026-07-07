"""
CLI entry point for the files-to-md converter.
"""

import os
import sys
import time
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.text import Text
from rich import box

from files_to_md import __version__
from files_to_md.converter import convert_file, find_documents

console = Console()


def _print_banner():
    """Print the application banner."""
    banner = Text()
    banner.append("FILES ", style="bold cyan")
    banner.append("> ", style="bold white")
    banner.append("MD", style="bold green")
    banner.append(f"  v{__version__}", style="dim")

    console.print(
        Panel(
            banner,
            subtitle="[dim]Powered by Marker[/dim]",
            border_style="blue",
            padding=(0, 2),
        )
    )
    console.print()


def _print_result(result: dict, show_source: bool = False):
    """Print the result of a single conversion."""
    if result["success"]:
        source = f" <- [dim]{result.get('source_file', '')}[/dim]" if show_source else ""
        console.print(f"  [green][OK][/green] {result['markdown_path']}{source}")
        if result.get("image_count", 0) > 0:
            console.print(
                f"    [dim] +- {result['image_count']} image(s) -> {result['images_dir']}[/dim]"
            )
    else:
        source = result.get("source_file", "unknown")
        console.print(f"  [red][FAIL][/red] {source}")
        console.print(f"    [red]{result['error']}[/red]")


@click.group(invoke_without_command=True)
@click.version_option(version=__version__, prog_name="files-to-md")
@click.pass_context
def cli(ctx):
    """
    Files to Markdown Converter

    Convert PDF and DOCX files to clean Markdown with support for tables, images, and formulas.

    \b
    Examples:
      files-to-md convert document.pdf
      files-to-md convert document.docx -o ./output
      files-to-md batch ./doc_folder -o ./md_output
      files-to-md batch ./doc_folder -o ./md_output --recursive
    """
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@cli.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.option(
    "-o", "--output-dir",
    type=click.Path(),
    default=None,
    help="Output directory. Defaults to same directory as input file.",
)
@click.option(
    "--no-images",
    is_flag=True,
    default=False,
    help="Don't extract images to separate files.",
)
@click.option(
    "--max-pages",
    type=int,
    default=None,
    help="Maximum number of pages to convert.",
)
@click.option(
    "--langs",
    type=str,
    default=None,
    help="Comma-separated language codes for OCR (e.g., 'en,es').",
)
def convert(input_file, output_dir, no_images, max_pages, langs):
    """Convert a single PDF or DOCX file to Markdown."""
    _print_banner()

    input_path = Path(input_file).resolve()

    if output_dir is None:
        output_dir = str(input_path.parent)

    console.print(f"[bold]Converting:[/bold] {input_path.name}")
    console.print(f"[bold]Output to:[/bold] {output_dir}")
    console.print()

    start = time.time()

    with console.status("[bold blue]Converting...[/bold blue]", spinner="dots"):
        result = convert_file(
            str(input_path),
            output_dir,
            extract_images=not no_images,
            max_pages=max_pages,
            langs=langs,
        )

    elapsed = time.time() - start

    _print_result(result)
    console.print()

    if result["success"]:
        console.print(f"[green]Done![/green] [dim]({elapsed:.1f}s)[/dim]")
    else:
        console.print(f"[red]Failed.[/red] [dim]({elapsed:.1f}s)[/dim]")
        sys.exit(1)


@cli.command()
@click.argument("input_dir", type=click.Path(exists=True, file_okay=False))
@click.option(
    "-o", "--output-dir",
    type=click.Path(),
    default="./output",
    help="Output directory. Defaults to './output'.",
)
@click.option(
    "--no-images",
    is_flag=True,
    default=False,
    help="Don't extract images to separate files.",
)
@click.option(
    "--max-pages",
    type=int,
    default=None,
    help="Maximum number of pages to convert per PDF.",
)
@click.option(
    "--langs",
    type=str,
    default=None,
    help="Comma-separated language codes for OCR.",
)
@click.option(
    "-r", "--recursive",
    is_flag=True,
    default=False,
    help="Search for PDFs in subdirectories.",
)
def batch(input_dir, output_dir, no_images, max_pages, langs, recursive):
    """Convert all PDF and DOCX files in a directory to Markdown."""
    _print_banner()

    input_path = Path(input_dir).resolve()

    doc_files = find_documents(input_path, recursive=recursive)

    if not doc_files:
        console.print(f"[yellow]No PDF or DOCX files found in {input_path}[/yellow]")
        sys.exit(1)

    console.print(f"[bold]Source:[/bold]  {input_path}")
    console.print(f"[bold]Output:[/bold]  {Path(output_dir).resolve()}")
    console.print(f"[bold]Files:[/bold]   {len(doc_files)} document(s) found")
    if recursive:
        console.print(f"[bold]Mode:[/bold]    recursive")
    console.print()

    start = time.time()
    success_count = 0
    fail_count = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Converting...", total=len(doc_files))

        for doc_file in doc_files:
            progress.update(task, description=f"[cyan]{doc_file.name}[/cyan]")

            # Preserve directory structure
            if recursive:
                relative = doc_file.parent.relative_to(input_path)
                file_output_dir = Path(output_dir) / relative
            else:
                file_output_dir = Path(output_dir)

            result = convert_file(
                str(doc_file),
                str(file_output_dir),
                extract_images=not no_images,
                max_pages=max_pages,
                langs=langs,
            )
            result["source_file"] = str(doc_file)

            if result["success"]:
                success_count += 1
            else:
                fail_count += 1

            _print_result(result, show_source=True)
            progress.advance(task)

    elapsed = time.time() - start
    console.print()

    # Summary table
    summary = Table(box=box.ROUNDED, border_style="blue", show_header=False)
    summary.add_column("Metric", style="bold")
    summary.add_column("Value")
    summary.add_row("Total", str(len(doc_files)))
    summary.add_row("Successful", f"[green]{success_count}[/green]")
    if fail_count > 0:
        summary.add_row("Failed", f"[red]{fail_count}[/red]")
    summary.add_row("Time", f"{elapsed:.1f}s")

    console.print(Panel(summary, title="[bold]Summary[/bold]", border_style="blue"))

    if fail_count > 0:
        sys.exit(1)


@cli.command()
def info():
    """Show system information and dependencies."""
    _print_banner()

    table = Table(box=box.ROUNDED, border_style="blue", title="System Info")
    table.add_column("Component", style="bold cyan")
    table.add_column("Status")

    # Python version
    table.add_row("Python", sys.version.split()[0])

    # Check marker-pdf
    try:
        import marker
        marker_version = getattr(marker, "__version__", "installed")
        table.add_row("marker-pdf", f"[green]{marker_version}[/green]")
    except ImportError:
        table.add_row("marker-pdf", "[red]not installed[/red]")

    # Check torch
    try:
        import torch
        gpu = "CUDA" if torch.cuda.is_available() else "CPU"
        table.add_row("PyTorch", f"[green]{torch.__version__}[/green] ({gpu})")
    except ImportError:
        table.add_row("PyTorch", "[red]not installed[/red]")

    # Check mammoth (DOCX support)
    try:
        from importlib.metadata import version as pkg_version
        table.add_row("mammoth", f"[green]{pkg_version('mammoth')}[/green]")
    except Exception:
        table.add_row("mammoth", "[red]not installed[/red]")

    # Check rich
    try:
        from importlib.metadata import version as pkg_version
        rich_version = pkg_version("rich")
        table.add_row("Rich", f"[green]{rich_version}[/green]")
    except Exception:
        table.add_row("Rich", "[red]not installed[/red]")

    console.print(table)


def main():
    cli()


if __name__ == "__main__":
    main()
