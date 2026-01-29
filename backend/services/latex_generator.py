"""
LaTeX Generator Service

Handles LaTeX template processing and validation.
Provides utilities for generating and cleaning LaTeX code.
"""

import logging
import re
from pathlib import Path
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


class LaTeXGenerator:
    """
    Handles LaTeX generation and template processing.

    Features:
    - Template loading and validation
    - Special character escaping
    - Code cleaning and formatting
    - Section extraction and manipulation
    """

    # Characters that need escaping in LaTeX
    SPECIAL_CHARS = {
        '%': r'\%',
        '&': r'\&',
        '$': r'\$',
        '#': r'\#',
        '_': r'\_',
        '{': r'\{',
        '}': r'\}',
        '~': r'\textasciitilde{}',
        '^': r'\textasciicircum{}',
        '\\': r'\textbackslash{}',
    }

    def __init__(self, template_path: Optional[str] = None):
        """
        Initialize LaTeX generator.

        Args:
            template_path: Path to default LaTeX template
        """
        self.template_path = template_path
        self._template_cache: Optional[str] = None

    def load_template(self, path: Optional[str] = None) -> str:
        """
        Load a LaTeX template from file.

        Args:
            path: Path to template (uses default if not provided)

        Returns:
            Template content
        """
        template_path = path or self.template_path

        if not template_path:
            return self._get_default_template()

        try:
            filepath = Path(template_path)
            if filepath.exists():
                self._template_cache = filepath.read_text(encoding="utf-8")
                return self._template_cache
        except Exception as e:
            logger.error(f"Failed to load template: {e}")

        return self._get_default_template()

    def _get_default_template(self) -> str:
        """Return a default resume template."""
        return r"""
\documentclass[11pt,a4paper]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[margin=0.75in]{geometry}
\usepackage{enumitem}
\usepackage{hyperref}
\usepackage{titlesec}
\usepackage{parskip}

% Section formatting
\titleformat{\section}{\large\bfseries}{}{0em}{}[\titlerule]
\titlespacing{\section}{0pt}{12pt plus 2pt minus 2pt}{4pt plus 2pt minus 2pt}

% List formatting
\setlist[itemize]{leftmargin=*, nosep, topsep=2pt}

% No page numbers
\pagestyle{empty}

% Hyperlink setup
\hypersetup{
    colorlinks=true,
    linkcolor=blue,
    urlcolor=blue
}

\begin{document}

% ============ HEADER ============
\begin{center}
    {\LARGE\bfseries YOUR NAME}\\[0.3em]
    City, State | email@example.com | (555) 123-4567\\
    \href{https://linkedin.com/in/yourprofile}{LinkedIn} |
    \href{https://github.com/yourusername}{GitHub}
\end{center}

% ============ SUMMARY ============
\section{Professional Summary}
Results-driven software engineer with X years of experience in building scalable applications.
Passionate about clean code, system design, and delivering impactful solutions.

% ============ SKILLS ============
\section{Technical Skills}
\textbf{Languages:} Python, JavaScript, TypeScript, Go \\
\textbf{Frameworks:} React, FastAPI, Django, Node.js \\
\textbf{Tools:} Docker, Kubernetes, Git, CI/CD, AWS \\
\textbf{Databases:} PostgreSQL, MongoDB, Redis

% ============ EXPERIENCE ============
\section{Experience}

\textbf{Senior Software Engineer} \hfill Company Name\\
\textit{Location} \hfill Month Year -- Present
\begin{itemize}
    \item Developed scalable microservices using Python and FastAPI, handling 10K+ requests/second
    \item Led a team of 4 engineers in migrating legacy systems to cloud-native architecture
    \item Implemented CI/CD pipelines reducing deployment time by 60\%
\end{itemize}

\textbf{Software Engineer} \hfill Previous Company\\
\textit{Location} \hfill Month Year -- Month Year
\begin{itemize}
    \item Built RESTful APIs serving 100K+ daily active users
    \item Optimized database queries resulting in 40\% performance improvement
    \item Mentored junior developers and conducted code reviews
\end{itemize}

% ============ PROJECTS ============
\section{Projects}

\textbf{Project Name} | \textit{Python, React, PostgreSQL}
\begin{itemize}
    \item Description of the project and its impact
    \item Key technical achievement with metrics
\end{itemize}

% ============ EDUCATION ============
\section{Education}
\textbf{Bachelor of Science in Computer Science} \hfill University Name\\
\textit{Relevant coursework: Data Structures, Algorithms, Systems Design} \hfill Year

\end{document}
"""

    def escape_latex(self, text: str) -> str:
        """
        Escape special LaTeX characters in text.

        Args:
            text: Raw text

        Returns:
            Text with escaped characters
        """
        # Handle backslash first (to avoid double-escaping)
        text = text.replace('\\', r'\textbackslash{}')

        # Escape other special characters
        for char, escaped in self.SPECIAL_CHARS.items():
            if char != '\\':  # Already handled
                text = text.replace(char, escaped)

        return text

    def clean_latex(self, latex_code: str) -> str:
        """
        Clean and validate LaTeX code.

        Args:
            latex_code: Raw LaTeX code

        Returns:
            Cleaned LaTeX code
        """
        # Remove markdown code blocks if present
        latex_code = re.sub(r'^```(?:latex|tex)?\s*', '', latex_code, flags=re.MULTILINE)
        latex_code = re.sub(r'\s*```$', '', latex_code, flags=re.MULTILINE)

        # Ensure document class exists
        if r'\documentclass' not in latex_code:
            latex_code = r'\documentclass[11pt,a4paper]{article}' + '\n' + latex_code

        # Ensure begin/end document
        if r'\begin{document}' not in latex_code:
            # Find a good insertion point
            match = re.search(r'(\\usepackage[^\n]+\n)', latex_code)
            if match:
                insert_pos = match.end()
                latex_code = (
                    latex_code[:insert_pos] +
                    '\n\\begin{document}\n' +
                    latex_code[insert_pos:]
                )
            else:
                latex_code = r'\begin{document}' + '\n' + latex_code

        if r'\end{document}' not in latex_code:
            latex_code = latex_code.rstrip() + '\n\n\\end{document}\n'

        # Fix common issues
        latex_code = self._fix_common_issues(latex_code)

        return latex_code.strip()

    def _fix_common_issues(self, latex_code: str) -> str:
        """Fix common LaTeX issues."""
        # Fix unescaped ampersands in text (not in command context)
        # This is a heuristic - won't catch all cases
        latex_code = re.sub(r'(?<![\\])&(?![a-zA-Z])', r'\\&', latex_code)

        # Fix unescaped percent signs (not at start of line)
        latex_code = re.sub(r'(?<!\\)(?<!^)%', r'\\%', latex_code)

        # Ensure proper itemize environments
        latex_code = re.sub(
            r'\\item\s*(?!.*\\begin\{itemize\})',
            r'\\item ',
            latex_code
        )

        return latex_code

    def extract_section(self, latex_code: str, section_name: str) -> Optional[str]:
        """
        Extract a specific section from LaTeX code.

        Args:
            latex_code: Full LaTeX document
            section_name: Name of section to extract

        Returns:
            Section content or None
        """
        # Pattern to match section start and content until next section
        pattern = rf'\\section\{{{section_name}\}}(.*?)(?=\\section|\\end\{{document\}})'
        match = re.search(pattern, latex_code, re.DOTALL | re.IGNORECASE)

        if match:
            return match.group(1).strip()

        return None

    def replace_section(
        self,
        latex_code: str,
        section_name: str,
        new_content: str
    ) -> str:
        """
        Replace a section's content.

        Args:
            latex_code: Full LaTeX document
            section_name: Name of section to replace
            new_content: New section content

        Returns:
            Modified LaTeX code
        """
        pattern = rf'(\\section\{{{section_name}\}})(.*?)(?=\\section|\\end\{{document\}})'

        def replacement(match):
            return match.group(1) + '\n' + new_content + '\n\n'

        return re.sub(pattern, replacement, latex_code, flags=re.DOTALL | re.IGNORECASE)

    def validate_latex(self, latex_code: str) -> Dict[str, Any]:
        """
        Validate LaTeX code for common issues.

        Args:
            latex_code: LaTeX code to validate

        Returns:
            Dictionary with validation results
        """
        issues = []
        warnings = []

        # Check for document class
        if r'\documentclass' not in latex_code:
            issues.append("Missing \\documentclass")

        # Check for begin/end document
        if r'\begin{document}' not in latex_code:
            issues.append("Missing \\begin{document}")
        if r'\end{document}' not in latex_code:
            issues.append("Missing \\end{document}")

        # Check for matching braces
        open_braces = latex_code.count('{') - latex_code.count(r'\{')
        close_braces = latex_code.count('}') - latex_code.count(r'\}')
        if open_braces != close_braces:
            issues.append(f"Unmatched braces: {open_braces} open, {close_braces} close")

        # Check for matching environments
        begins = re.findall(r'\\begin\{(\w+)\}', latex_code)
        ends = re.findall(r'\\end\{(\w+)\}', latex_code)
        if sorted(begins) != sorted(ends):
            issues.append("Unmatched begin/end environments")

        # Check for unescaped special characters (warnings)
        for char in ['%', '&', '$', '#']:
            pattern = rf'(?<!\\){re.escape(char)}'
            if char == '%':
                # Allow % at line start (comments)
                matches = re.findall(rf'(?<!\\)(?<!^){re.escape(char)}', latex_code, re.MULTILINE)
            else:
                matches = re.findall(pattern, latex_code)
            if matches:
                warnings.append(f"Potentially unescaped '{char}' found")

        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings
        }

    def format_bullet_points(self, items: List[str]) -> str:
        """
        Format a list of items as LaTeX itemize.

        Args:
            items: List of bullet point texts

        Returns:
            LaTeX itemize environment
        """
        if not items:
            return ""

        lines = [r'\begin{itemize}']
        for item in items:
            escaped = self.escape_latex(item)
            lines.append(f'    \\item {escaped}')
        lines.append(r'\end{itemize}')

        return '\n'.join(lines)

    def format_skills_section(self, skills: Dict[str, List[str]]) -> str:
        """
        Format skills as a LaTeX section.

        Args:
            skills: Dictionary of category -> skill list

        Returns:
            Formatted LaTeX skills section
        """
        lines = [r'\section{Technical Skills}']

        for category, skill_list in skills.items():
            escaped_skills = [self.escape_latex(s) for s in skill_list]
            lines.append(f'\\textbf{{{category}:}} {", ".join(escaped_skills)} \\\\')

        return '\n'.join(lines)
