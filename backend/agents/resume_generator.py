"""
Resume Generator Agent [SONNET - EXPENSIVE]

Generates ATS-optimized resumes tailored to specific job descriptions.
Uses Sonnet model for high-quality output - THIS IS THE MOST CRITICAL AGENT.

WHY SONNET: This agent's output is what the candidate submits to employers.
Quality directly impacts:
- ATS pass rate
- Interview callbacks
- Career outcomes
"""

import logging
import re
from typing import Dict, Any, List, Optional, Union
from pathlib import Path

from anthropic import Anthropic, AsyncAnthropic

from backend.agents.base_agent import BaseAgent, AgentParseError, AgentExecutionError
from backend.services.token_tracker import TokenTracker
from backend.models.schemas import (
    JobDescription,
    CandidateProfile,
    GeneratedResume
)

logger = logging.getLogger(__name__)


class ResumeGeneratorAgent(BaseAgent):
    """
    Generates ATS-optimized resumes in LaTeX format.

    Model: SONNET (EXPENSIVE) - Quality is CRITICAL. This output goes to employers.

    Capabilities:
    - Match skills from profile to JD requirements
    - Rewrite bullet points with JD keywords
    - Optimize for ATS (keyword density, formatting)
    - Generate clean, compilable LaTeX code
    - Follow exact template format
    """

    def __init__(
        self,
        client: Union[Anthropic, AsyncAnthropic],
        token_tracker: TokenTracker,
        latex_template_path: Optional[str] = None,
        latex_generator: Optional[Any] = None,
        google_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None
    ):
        """
        Initialize the Resume Generator agent.

        Args:
            client: Anthropic API client
            token_tracker: Token usage tracker
            latex_template_path: Path to LaTeX template file
            latex_generator: LaTeX compilation service
            google_api_key: Google API key (not used - this agent uses Claude)
            groq_api_key: Groq API key (not used - this agent uses Claude)
        """
        super().__init__(client, token_tracker, google_api_key, groq_api_key)
        self.latex_template_path = latex_template_path
        self.latex_generator = latex_generator
        self._template_cache = None

        logger.info(f"ResumeGeneratorAgent initialized with model: {self.model}")

    def get_system_prompt(self) -> str:
        """Return the system prompt for resume generation."""
        return """You are an expert ATS resume writer. Your resumes achieve 97%+ ATS scores by perfectly mirroring job description keywords.

CRITICAL ATS RULES (97%+ SCORE):
1. MIRROR EVERY KEYWORD: Copy required skills from the JD word-for-word into your resume. If JD says "statistical analysis", write "statistical analysis" - NOT "stats" or "data analysis".
2. SKILLS SECTION: List EVERY required and preferred skill from the JD verbatim. This is where most ATS points come from.
3. STANDARD HEADERS ONLY: Summary, Education, Technical Skills, Experience, Projects - these exact words.
4. NO ATS-BREAKING ELEMENTS: No tables, no columns, no graphics, no icons, no special characters beyond basic LaTeX.
5. KEYWORD DENSITY: Each required skill must appear at least 2x in the resume (once in Skills, once in Experience/Projects).
6. EXACT PHRASE MATCHING: Use the JD's exact phrases. If JD says "end-to-end data pipeline", use that exact phrase.
7. QUANTIFY EVERYTHING: Every bullet must have a number (%, $, users, records, latency, accuracy, etc.)

BULLET POINT FORMULA:
[Action Verb] + [What you did] + [using JD keyword/technology] + [quantified result]
Example: "Built real-time data pipeline using Apache Kafka, processing 50K events/sec with 99.9% uptime"

STRICT 1-PAGE RULES:
- Use 10pt font and 0.4in margins
- Summary: 2 lines MAX - include top 3-4 JD keywords
- Education: 1 entry, 1 line
- Technical Skills: 3 categories, list ALL JD skills here
- Experience: 2 roles MAX, 3 bullets each, each bullet under 2 lines
- Projects: 3 projects, 2 bullets each, each bullet under 2 lines
- NO filler words, NO generic phrases like "team player" or "detail-oriented"

CUSTOM LATEX TEMPLATE COMMANDS (YOU MUST USE THESE):
- \\resumeSubheading{Title}{Date}{Subtitle}{Location} - For experience/education entries
- \\resumeProjectHeading{\\textbf{Project Name}}{Date} - For project headers
- \\resumeItem{content} - For bullet points within lists
- \\begin{resumeSubHeadingList} / \\end{resumeSubHeadingList} - Wrapper for sections
- \\begin{resumeItemList} / \\end{resumeItemList} - Wrapper for bullet lists

PACKAGES RESTRICTION (BasicTeX compatible ONLY):
- ONLY use: geometry, hyperref
- DO NOT use: titlesec, enumitem, fancyhdr, fullpage, tabularx, xcolor, babel
- Use \\section* for section headers (starred version)
- Use \\makeatletter/\\makeatother to redefine \\section formatting
- Use basic \\begin{itemize} for skills lists
- Use \\begin{list} for custom heading lists

LaTeX Rules:
1. Follow the provided template structure EXACTLY using the custom commands
2. Escape special characters: % (use \\%), & (use \\&), $ (use \\$), # (use \\#), _ (use \\_)
3. Use $|$ for pipe separators in header
4. Ensure output compiles with BasicTeX (pdflatex) without errors
5. Keep the preamble (documentclass, packages, command definitions) exactly as in template

Output ONLY valid LaTeX code, no explanations or markdown."""

    async def execute(
        self,
        job_description: JobDescription,
        candidate_profile: CandidateProfile,
        template: Optional[str] = None,
        output_name: Optional[str] = None
    ) -> GeneratedResume:
        """
        Generate an ATS-optimized resume.

        Args:
            job_description: Target job description
            candidate_profile: Analyzed candidate profile
            template: Optional LaTeX template (uses default if not provided)
            output_name: Optional output filename (without extension)

        Returns:
            GeneratedResume with LaTeX content and optional PDF path
        """
        logger.info(
            f"Generating resume for {job_description.job_title} at {job_description.company}"
        )

        # Get template
        latex_template = template or self._load_template()

        if not latex_template:
            latex_template = self._get_default_template()

        # Build the generation prompt
        prompt = self._build_generation_prompt(
            job_description,
            candidate_profile,
            latex_template
        )

        messages = [{"role": "user", "content": prompt}]

        # Call LLM with Sonnet for best quality
        latex_code = await self.call_llm(messages, max_tokens=4000, temperature=0.4)

        # Clean up the LaTeX code
        clean_latex = self._clean_latex(latex_code)

        # Extract keywords included
        keywords_included = self._extract_keywords_used(
            clean_latex,
            job_description.required_skills + job_description.preferred_skills
        )

        # Compile to PDF if generator available
        pdf_path = None
        tex_path = None

        # Generate output filename from job details if not provided
        if not output_name:
            from datetime import datetime
            import re
            safe_company = re.sub(r'[^\w\s-]', '', job_description.company).replace(' ', '_')
            safe_role = re.sub(r'[^\w\s-]', '', job_description.job_title).replace(' ', '_')
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_name = f"{safe_company}_{safe_role}_resume_{timestamp}"

        if self.latex_generator:
            try:
                result = self.latex_generator.compile_to_pdf(clean_latex, output_name=output_name)
                pdf_path = result.get("pdf_path")
                tex_path = result.get("tex_path")
                if result.get("success"):
                    logger.info(f"PDF generated: {pdf_path}")
                else:
                    logger.error(f"PDF compilation errors: {result.get('errors')}")
            except Exception as e:
                logger.error(f"LaTeX compilation failed: {e}")

        return GeneratedResume(
            latex_content=clean_latex,
            pdf_path=pdf_path,
            tex_path=tex_path,
            keywords_included=keywords_included,
            ats_score=self._estimate_ats_score(clean_latex, job_description)
        )

    def _load_template(self) -> Optional[str]:
        """Load LaTeX template from file."""
        if self._template_cache:
            return self._template_cache

        if not self.latex_template_path:
            return None

        try:
            path = Path(self.latex_template_path)
            if path.exists():
                self._template_cache = path.read_text()
                return self._template_cache
        except Exception as e:
            logger.error(f"Failed to load template: {e}")

        return None

    def _get_default_template(self) -> str:
        """Return a default LaTeX template compatible with BasicTeX."""
        return r"""
\documentclass[letterpaper,10pt]{article}

\usepackage[margin=0.4in]{geometry}
\usepackage[hidelinks]{hyperref}

\pagestyle{empty}

% Tight spacing for 1-page resume
\setlength{\parindent}{0pt}
\setlength{\parskip}{0pt}

\makeatletter
\renewcommand{\section}{\@startsection{section}{1}{0pt}{-1.2ex plus -0.5ex minus -.2ex}{0.3ex plus .1ex}{\normalfont\large\bfseries\scshape}}
\makeatother

% Custom resume commands
\newcommand{\resumeItem}[1]{\item \small{#1}}

\newcommand{\resumeSubheading}[4]{
  \vspace{-2pt}\item[]
    \textbf{#1} \hfill #2 \\
    \textit{\small#3} \hfill \textit{\small #4}
  \vspace{-2pt}
}

\newcommand{\resumeProjectHeading}[2]{
    \item[] \small\textbf{#1} \hfill #2
}

\newenvironment{resumeSubHeadingList}{\begin{list}{}{\leftmargin=0pt \itemsep=1pt \parsep=0pt}}{\end{list}}
\newenvironment{resumeItemList}{\begin{itemize}\setlength{\itemsep}{0pt}\setlength{\parskip}{0pt}\setlength{\parsep}{0pt}}{\end{itemize}\vspace{-4pt}}

\begin{document}

% Header
\begin{center}
    \textbf{\LARGE CANDIDATE NAME} \\ \vspace{2pt}
    \small Phone $|$ Email $|$ LinkedIn $|$ GitHub
\end{center}
\vspace{-8pt}
\noindent\rule{\textwidth}{0.4pt}

% Summary
\section*{Summary}
\small{Brief 2-3 line professional summary.}

% Education
\section*{Education}
\begin{resumeSubHeadingList}
    \resumeSubheading{University}{Graduation Date}{Degree}{Location}
\end{resumeSubHeadingList}

% Technical Skills
\section*{Technical Skills}
\begin{itemize}
    \setlength{\itemsep}{0pt}
    \item[] \textbf{Category 1:} Skills
    \item[] \textbf{Category 2:} Skills
\end{itemize}

% Experience
\section*{Experience}
\begin{resumeSubHeadingList}
    \resumeSubheading{Job Title}{Date}{Company}{Location}
    \begin{resumeItemList}
        \resumeItem{Achievement with metrics}
    \end{resumeItemList}
\end{resumeSubHeadingList}

% Projects
\section*{Projects}
\begin{resumeSubHeadingList}
    \resumeProjectHeading{Project Name}{Date}
    \begin{resumeItemList}
        \resumeItem{Description with impact}
    \end{resumeItemList}
\end{resumeSubHeadingList}

\end{document}
"""

    def _build_generation_prompt(
        self,
        jd: JobDescription,
        profile: CandidateProfile,
        template: str
    ) -> str:
        """Build the prompt for resume generation."""

        # Format skills matching section
        matching_skills = []
        all_profile_skills = (
            profile.primary_languages +
            profile.frameworks +
            profile.tools +
            [s.name for s in profile.technical_skills]
        )

        for skill in jd.required_skills:
            skill_lower = skill.lower()
            for ps in all_profile_skills:
                if skill_lower in ps.lower() or ps.lower() in skill_lower:
                    matching_skills.append(f"{skill} ✓")
                    break

        # Format projects (TOP 3 ONLY for 1-page resume)
        projects_text = ""
        for proj in profile.top_projects[:3]:  # LIMIT TO 3 PROJECTS
            projects_text += f"""
Project: {proj.name}
- Description: {proj.description}
- Technologies: {', '.join(proj.technologies)}
- Achievements: {'; '.join(proj.achievements) if proj.achievements else 'Not specified'}
- Relevance Score: {proj.relevance_score or 'N/A'}
"""

        # Load reference resume if available
        reference_resume = self._load_reference_resume()

        reference_section = ""
        if reference_resume:
            reference_section = f"""
REFERENCE RESUME (use this as baseline for candidate info, experience, and writing style):
{reference_resume}

IMPORTANT: Use the reference resume as the source of truth for:
- Candidate's personal information (name, contact, links)
- Past experience and job descriptions
- Education details
- Existing projects and achievements
Then ADAPT the content to match the target job description by:
- Reordering skills to prioritize JD-relevant ones
- Rewriting bullet points to include JD keywords naturally
- Emphasizing relevant projects and experience
"""

        return f"""Generate an ATS-optimized resume in LaTeX format for this job application.

TARGET ROLE: {jd.job_title} at {jd.company}

JOB REQUIREMENTS:
- Required Skills: {', '.join(jd.required_skills)}
- Preferred Skills: {', '.join(jd.preferred_skills)}
- Key Responsibilities: {'; '.join(jd.responsibilities[:5])}
{reference_section}
CANDIDATE PROFILE FROM GITHUB:
- Primary Languages: {', '.join(profile.primary_languages)}
- Frameworks: {', '.join(profile.frameworks)}
- Tools: {', '.join(profile.tools)}
- Areas of Expertise: {', '.join(profile.areas_of_expertise)}

SKILL MATCHES WITH JD:
{', '.join(matching_skills) if matching_skills else 'Identify transferable skills'}

GITHUB PROJECTS (supplement reference resume if needed):
{projects_text}

JD RELEVANCE SUMMARY:
{profile.jd_relevance_summary or 'Tailor resume to match job requirements'}

LATEX TEMPLATE (YOU MUST USE THESE EXACT CUSTOM COMMANDS):
{template}

CRITICAL INSTRUCTIONS:
1. Use the EXACT LaTeX template structure with custom commands (\\resumeSubheading, \\resumeItem, etc.)
2. Keep the document preamble (packages, command definitions) exactly as in template
3. Tailor the Summary section to the target role
4. Reorder Technical Skills to prioritize JD-relevant skills FIRST
5. Rewrite experience bullet points to naturally include JD keywords
6. Include quantifiable metrics (percentages, numbers, scale)
7. Escape special LaTeX characters: % -> \\%, & -> \\&, $ -> \\$
8. Output ONLY valid LaTeX code that compiles - no markdown, no explanations

Generate the complete LaTeX resume now:"""

    def _load_reference_resume(self) -> Optional[str]:
        """Load the reference resume content if available."""
        reference_path = Path("data/reference_resume.tex")
        if reference_path.exists():
            try:
                return reference_path.read_text(encoding="utf-8")
            except Exception as e:
                logger.warning(f"Could not load reference resume: {e}")
        return None

    def _clean_latex(self, latex_code: str) -> str:
        """Clean and validate LaTeX code."""
        # Remove markdown code blocks if present
        latex_code = re.sub(r'^```(?:latex|tex)?\s*', '', latex_code, flags=re.MULTILINE)
        latex_code = re.sub(r'\s*```$', '', latex_code, flags=re.MULTILINE)

        # Ensure document class exists
        if r'\documentclass' not in latex_code:
            latex_code = r'\documentclass[11pt,a4paper]{article}' + '\n' + latex_code

        # Ensure begin/end document
        if r'\begin{document}' not in latex_code:
            # Find where to insert
            if r'\usepackage' in latex_code:
                last_usepackage = latex_code.rfind(r'\usepackage')
                end_of_line = latex_code.find('\n', last_usepackage)
                latex_code = (
                    latex_code[:end_of_line + 1] +
                    '\n\\begin{document}\n' +
                    latex_code[end_of_line + 1:]
                )

        if r'\end{document}' not in latex_code:
            latex_code += '\n\\end{document}'

        return latex_code.strip()

    def _extract_keywords_used(
        self,
        latex_code: str,
        keywords: List[str]
    ) -> List[str]:
        """Extract which JD keywords appear in the resume."""
        found = []
        latex_lower = latex_code.lower()

        for keyword in keywords:
            if keyword.lower() in latex_lower:
                found.append(keyword)

        return found

    def _estimate_ats_score(
        self,
        latex_code: str,
        jd: JobDescription
    ) -> float:
        """Estimate ATS compatibility score (0-1)."""
        score = 0.0
        latex_lower = latex_code.lower()

        # Required skills matching (40% of score) - most important
        req_matched = 0
        req_missed = []
        if jd.required_skills:
            for k in jd.required_skills:
                if k.lower() in latex_lower:
                    req_matched += 1
                else:
                    req_missed.append(k)
            score += 0.40 * (req_matched / len(jd.required_skills))

        # Preferred skills matching (20% of score)
        pref_matched = 0
        if jd.preferred_skills:
            pref_matched = sum(1 for k in jd.preferred_skills if k.lower() in latex_lower)
            score += 0.20 * (pref_matched / len(jd.preferred_skills))
        else:
            score += 0.20

        # Standard sections present (20% of score)
        standard_sections = ['summary', 'skills', 'experience', 'education', 'projects']
        sections_found = sum(1 for s in standard_sections if s in latex_lower)
        score += 0.20 * (sections_found / len(standard_sections))

        # Keyword density - skills appear 2+ times (10% of score)
        density_matched = 0
        if jd.required_skills:
            density_matched = sum(1 for k in jd.required_skills if latex_lower.count(k.lower()) >= 2)
            score += 0.10 * (density_matched / len(jd.required_skills))

        # No problematic elements (10% of score)
        problems = 0
        if r'\includegraphics' in latex_code:
            problems += 1
        if r'\begin{tabular}' in latex_code:
            problems += 0.5
        if r'\begin{multicols}' in latex_code:
            problems += 0.5
        score += 0.10 * max(0, 1 - problems)

        final_score = round(min(1.0, score), 2)

        logger.info(
            f"ATS Score: {final_score*100:.0f}% | "
            f"Required: {req_matched}/{len(jd.required_skills)} | "
            f"Preferred: {pref_matched}/{len(jd.preferred_skills)} | "
            f"Sections: {sections_found}/5 | "
            f"Density: {density_matched}/{len(jd.required_skills)} | "
            f"Missed keywords: {req_missed[:10]}"
        )

        return final_score

    async def regenerate_section(
        self,
        section: str,
        current_latex: str,
        feedback: str
    ) -> str:
        """Regenerate a specific section based on feedback."""
        messages = [
            {
                "role": "user",
                "content": f"""Improve this {section} section of a LaTeX resume based on feedback.

Current LaTeX:
{current_latex}

Feedback:
{feedback}

Output ONLY the improved LaTeX code for this section."""
            }
        ]

        return await self.call_llm(messages, max_tokens=1500, temperature=0.4)
