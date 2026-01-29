#!/usr/bin/env python3
"""
Compile all .tex files in data/generated to PDF and clean up.

Usage:
    python compile_to_pdf.py
"""

import subprocess
import os
from pathlib import Path
import shutil


def compile_tex_to_pdf(tex_file: Path, output_dir: Path) -> bool:
    """
    Compile a single .tex file to PDF using pdflatex.

    Args:
        tex_file: Path to the .tex file
        output_dir: Directory for output files

    Returns:
        True if successful, False otherwise
    """
    print(f"Compiling: {tex_file.name}")

    try:
        # Run pdflatex twice (for references)
        for i in range(2):
            result = subprocess.run(
                [
                    "pdflatex",
                    "-interaction=nonstopmode",
                    "-output-directory", str(output_dir),
                    str(tex_file)
                ],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=str(output_dir)
            )

        # Check if PDF was created
        pdf_file = output_dir / f"{tex_file.stem}.pdf"
        if pdf_file.exists():
            print(f"  ✓ Created: {pdf_file.name}")
            return True
        else:
            print(f"  ✗ Failed to create PDF")
            if result.stderr:
                print(f"    Error: {result.stderr[:500]}")
            return False

    except subprocess.TimeoutExpired:
        print(f"  ✗ Compilation timed out")
        return False
    except FileNotFoundError:
        print(f"  ✗ pdflatex not found. Please install LaTeX.")
        return False
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False


def clean_auxiliary_files(output_dir: Path):
    """Remove auxiliary LaTeX files."""
    aux_extensions = ['.aux', '.log', '.out', '.toc', '.lof', '.lot', '.fls', '.fdb_latexmk', '.synctex.gz']

    for ext in aux_extensions:
        for f in output_dir.glob(f"*{ext}"):
            f.unlink()
            print(f"  Cleaned: {f.name}")


def main():
    # Directory containing .tex files
    generated_dir = Path("data/generated")

    if not generated_dir.exists():
        print(f"Directory not found: {generated_dir}")
        return

    # Find all .tex files
    tex_files = list(generated_dir.glob("*.tex"))

    if not tex_files:
        print("No .tex files found in data/generated/")
        return

    print(f"Found {len(tex_files)} .tex file(s) to compile\n")

    successful = 0
    failed = 0

    for tex_file in tex_files:
        if compile_tex_to_pdf(tex_file, generated_dir):
            successful += 1
            # Remove .tex file after successful compilation
            tex_file.unlink()
            print(f"  Removed: {tex_file.name}")
        else:
            failed += 1
        print()

    # Clean up auxiliary files
    print("Cleaning up auxiliary files...")
    clean_auxiliary_files(generated_dir)

    print(f"\n{'='*50}")
    print(f"Compilation complete!")
    print(f"  Successful: {successful}")
    print(f"  Failed: {failed}")

    # List remaining PDF files
    pdf_files = list(generated_dir.glob("*.pdf"))
    if pdf_files:
        print(f"\nPDF files in {generated_dir}:")
        for pdf in sorted(pdf_files):
            size_kb = pdf.stat().st_size / 1024
            print(f"  - {pdf.name} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
