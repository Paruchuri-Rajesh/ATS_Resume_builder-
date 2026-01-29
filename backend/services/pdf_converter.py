"""
PDF Converter Service

Converts LaTeX documents to PDF using various backends.
Supports pdflatex, xelatex, and reportlab as fallback.
"""

import logging
import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any, Optional
import os

logger = logging.getLogger(__name__)


class PDFConverter:
    """
    Converts LaTeX documents to PDF.

    Backends (in order of preference):
    1. pdflatex - Standard LaTeX
    2. xelatex - Better Unicode support
    3. reportlab - Pure Python fallback (limited)

    Features:
    - Automatic backend detection
    - Temporary file management
    - Error handling and reporting
    """

    def __init__(
        self,
        output_dir: str = "data/generated",
        backend: Optional[str] = None,
        cleanup: bool = True
    ):
        """
        Initialize PDF converter.

        Args:
            output_dir: Directory for output files
            backend: Preferred backend (pdflatex, xelatex, or auto)
            cleanup: Whether to clean up temporary files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.cleanup = cleanup

        # Detect available backend
        if backend and backend != "auto":
            self.backend = backend
        else:
            self.backend = self._detect_backend()

        logger.info(f"PDFConverter initialized with backend: {self.backend}")

    def _detect_backend(self) -> str:
        """Detect the best available LaTeX backend."""
        # Check for pdflatex
        if shutil.which("pdflatex"):
            return "pdflatex"

        # Check for xelatex
        if shutil.which("xelatex"):
            return "xelatex"

        # Check for latexmk
        if shutil.which("latexmk"):
            return "latexmk"

        # Fallback to reportlab
        try:
            import reportlab
            return "reportlab"
        except ImportError:
            pass

        logger.warning("No LaTeX backend found, PDF generation will fail")
        return "none"

    def compile_to_pdf(
        self,
        latex_content: str,
        output_name: Optional[str] = None,
        keep_tex: bool = True
    ) -> Dict[str, Any]:
        """
        Compile LaTeX content to PDF.

        Args:
            latex_content: LaTeX document content
            output_name: Optional output filename (without extension)
            keep_tex: Whether to keep the .tex file

        Returns:
            Dictionary with pdf_path, tex_path, and status
        """
        result = {
            "success": False,
            "pdf_path": None,
            "tex_path": None,
            "log": "",
            "errors": []
        }

        if self.backend == "none":
            result["errors"].append("No LaTeX backend available")
            return result

        if self.backend == "reportlab":
            return self._compile_with_reportlab(latex_content, output_name)

        # Use LaTeX-based backend
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Write LaTeX file
            tex_file = temp_path / "document.tex"
            tex_file.write_text(latex_content, encoding="utf-8")

            # Compile
            try:
                compile_result = self._run_latex_compiler(tex_file, temp_path)
                result["log"] = compile_result.get("log", "")

                if compile_result.get("success"):
                    # Copy output files
                    pdf_file = temp_path / "document.pdf"

                    if pdf_file.exists():
                        # Generate output filename
                        if output_name:
                            out_name = output_name
                        else:
                            import uuid
                            out_name = f"document_{uuid.uuid4().hex[:8]}"

                        # Copy PDF
                        output_pdf = self.output_dir / f"{out_name}.pdf"
                        shutil.copy(pdf_file, output_pdf)
                        result["pdf_path"] = str(output_pdf)
                        result["success"] = True

                        # Optionally keep tex file
                        if keep_tex:
                            output_tex = self.output_dir / f"{out_name}.tex"
                            shutil.copy(tex_file, output_tex)
                            result["tex_path"] = str(output_tex)
                else:
                    result["errors"] = compile_result.get("errors", ["Compilation failed"])

            except Exception as e:
                logger.error(f"PDF compilation failed: {e}")
                result["errors"].append(str(e))

        return result

    def _run_latex_compiler(
        self,
        tex_file: Path,
        work_dir: Path
    ) -> Dict[str, Any]:
        """Run the LaTeX compiler."""
        result = {
            "success": False,
            "log": "",
            "errors": []
        }

        # Build command based on backend
        if self.backend == "latexmk":
            cmd = [
                "latexmk",
                "-pdf",
                "-interaction=nonstopmode",
                "-output-directory=" + str(work_dir),
                str(tex_file)
            ]
        else:
            cmd = [
                self.backend,
                "-interaction=nonstopmode",
                "-output-directory=" + str(work_dir),
                str(tex_file)
            ]

        try:
            # Run twice for references
            for _ in range(2):
                process = subprocess.run(
                    cmd,
                    cwd=str(work_dir),
                    capture_output=True,
                    text=True,
                    timeout=60
                )

            result["log"] = process.stdout + process.stderr

            # Check for PDF output
            pdf_file = work_dir / "document.pdf"
            if pdf_file.exists():
                result["success"] = True
            else:
                # Parse errors from log
                errors = self._parse_latex_errors(result["log"])
                result["errors"] = errors if errors else ["PDF not generated"]

        except subprocess.TimeoutExpired:
            result["errors"].append("Compilation timed out")
        except FileNotFoundError:
            result["errors"].append(f"Compiler not found: {self.backend}")
        except Exception as e:
            result["errors"].append(str(e))

        return result

    def _parse_latex_errors(self, log: str) -> list:
        """Parse LaTeX log for errors."""
        errors = []

        # Common error patterns
        patterns = [
            r'! (.*?)(?=\n)',
            r'Error: (.*?)(?=\n)',
            r'Missing \$ inserted',
            r'Undefined control sequence',
            r'File .* not found',
        ]

        import re
        for pattern in patterns:
            matches = re.findall(pattern, log)
            errors.extend(matches)

        return list(set(errors))[:5]  # Limit to 5 unique errors

    def _compile_with_reportlab(
        self,
        latex_content: str,
        output_name: Optional[str]
    ) -> Dict[str, Any]:
        """
        Fallback compilation using reportlab.

        Note: This provides very limited LaTeX support.
        Only basic text extraction will work.
        """
        result = {
            "success": False,
            "pdf_path": None,
            "tex_path": None,
            "log": "Using reportlab fallback (limited LaTeX support)",
            "errors": []
        }

        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

            # Extract text content (very basic)
            import re
            text = latex_content

            # Remove LaTeX commands (very naive)
            text = re.sub(r'\\[a-zA-Z]+\{([^}]*)\}', r'\1', text)
            text = re.sub(r'\\[a-zA-Z]+', '', text)
            text = re.sub(r'[{}\\]', '', text)

            # Generate output filename
            if output_name:
                out_name = output_name
            else:
                import uuid
                out_name = f"document_{uuid.uuid4().hex[:8]}"

            output_pdf = self.output_dir / f"{out_name}.pdf"

            # Create PDF
            doc = SimpleDocTemplate(str(output_pdf), pagesize=A4)
            styles = getSampleStyleSheet()
            story = []

            # Add paragraphs
            for para in text.split('\n\n'):
                para = para.strip()
                if para:
                    story.append(Paragraph(para, styles['Normal']))
                    story.append(Spacer(1, 12))

            doc.build(story)

            result["success"] = True
            result["pdf_path"] = str(output_pdf)

            # Save tex file
            tex_path = self.output_dir / f"{out_name}.tex"
            tex_path.write_text(latex_content)
            result["tex_path"] = str(tex_path)

            logger.warning("Used reportlab fallback - PDF quality may be limited")

        except ImportError:
            result["errors"].append("reportlab not installed")
        except Exception as e:
            result["errors"].append(str(e))

        return result

    def check_latex_installation(self) -> Dict[str, Any]:
        """
        Check LaTeX installation status.

        Returns:
            Dictionary with installation info
        """
        info = {
            "available": self.backend != "none",
            "backend": self.backend,
            "backends_found": []
        }

        # Check all possible backends
        for backend in ["pdflatex", "xelatex", "lualatex", "latexmk"]:
            if shutil.which(backend):
                info["backends_found"].append(backend)

        try:
            import reportlab
            info["backends_found"].append("reportlab")
        except ImportError:
            pass

        return info

    def get_output_files(self, prefix: Optional[str] = None) -> list:
        """
        List generated PDF files.

        Args:
            prefix: Optional filename prefix filter

        Returns:
            List of file info dictionaries
        """
        files = []

        for pdf_file in self.output_dir.glob("*.pdf"):
            if prefix and not pdf_file.name.startswith(prefix):
                continue

            files.append({
                "name": pdf_file.name,
                "path": str(pdf_file),
                "size": pdf_file.stat().st_size,
                "created": pdf_file.stat().st_ctime
            })

        return sorted(files, key=lambda f: f["created"], reverse=True)
