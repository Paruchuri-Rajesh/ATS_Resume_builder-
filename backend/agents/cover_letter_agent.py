"""
Cover Letter Agent [HAIKU - CHEAP]

Generates personalized cover letters to complement resumes.
Uses Haiku model as this is more template-based writing.

WHY HAIKU: Cover letters are:
- More formulaic/template-based than resumes
- Less critical for ATS (no keyword optimization needed)
- The resume already did the heavy skill matching
- Quality is still good with Haiku for this task
"""

import logging
import re
from typing import Dict, Any, List, Optional, Union
from pathlib import Path

from anthropic import Anthropic, AsyncAnthropic

from backend.agents.base_agent import BaseAgent
from backend.services.token_tracker import TokenTracker
from backend.models.schemas import (
    JobDescription,
    CandidateProfile,
    GeneratedCoverLetter
)

logger = logging.getLogger(__name__)


class CoverLetterAgent(BaseAgent):
    """
    Generates personalized cover letters.

    Model: HAIKU (CHEAP) - Template-based writing, resume already did heavy lifting.

    Capabilities:
    - Write personalized cover letters for specific companies
    - Reference relevant projects from GitHub profile
    - Match tone to company culture
    - Output in LaTeX format
    """

    def __init__(
        self,
        client: Union[Anthropic, AsyncAnthropic],
        token_tracker: TokenTracker,
        latex_generator: Optional[Any] = None,
        google_api_key: Optional[str] = None
    ):
        """
        Initialize the Cover Letter agent.

        Args:
            client: Anthropic API client
            token_tracker: Token usage tracker
            latex_generator: Optional LaTeX compilation service
            google_api_key: Google API key for Gemini models
        """
        super().__init__(client, token_tracker, google_api_key)
        self.latex_generator = latex_generator

        logger.info(f"CoverLetterAgent initialized with model: {self.model} (CHEAP)")

    def get_system_prompt(self) -> str:
        """Return the system prompt for cover letter generation."""
        return """You are a professional cover letter writer.

Write concise, compelling cover letters that complement the resume.

Structure (3-4 paragraphs max):
1. Opening Hook: Attention-grabbing start + position applying for
2. Body 1: Most relevant qualification/experience with specific example
3. Body 2: Why this specific company excites you
4. Closing: Call to action and thank you

Guidelines:
- Keep it under 400 words
- Be specific, not generic (reference actual projects/company details)
- Show genuine enthusiasm for the company's mission
- Professional but not overly formal
- Confident without being arrogant
- Reference 1-2 specific projects that demonstrate relevant skills

Avoid:
- "I am writing to apply for..." (boring opener)
- Restating your entire resume
- Generic flattery ("your prestigious company")
- Mentioning salary or benefits
- Excessive use of "I"

Output in LaTeX format for consistent styling with resume.

Example LaTeX structure:
\\documentclass[11pt,a4paper]{letter}
\\usepackage[margin=1in]{geometry}
\\begin{document}
\\opening{Dear Hiring Manager,}
[Content]
\\closing{Sincerely,}
\\end{document}"""

    async def execute(
        self,
        job_description: JobDescription,
        candidate_profile: CandidateProfile,
        resume_summary: Optional[str] = None
    ) -> GeneratedCoverLetter:
        """
        Generate a cover letter.

        Args:
            job_description: Target job description
            candidate_profile: Analyzed candidate profile
            resume_summary: Optional summary of the generated resume

        Returns:
            GeneratedCoverLetter with LaTeX content
        """
        logger.info(
            f"Generating cover letter for {job_description.job_title} at {job_description.company}"
        )

        # Build the generation prompt
        prompt = self._build_generation_prompt(
            job_description,
            candidate_profile,
            resume_summary
        )

        messages = [{"role": "user", "content": prompt}]

        # Call LLM with Haiku (cost-effective for this task)
        latex_code = await self.call_llm(messages, max_tokens=2000, temperature=0.7)

        # Clean up the LaTeX code
        clean_latex = self._clean_latex(latex_code)

        # Extract key points for reference
        key_points = self._extract_key_points(clean_latex)

        # Compile to PDF if generator available
        pdf_path = None
        tex_path = None

        if self.latex_generator:
            try:
                result = self.latex_generator.compile_to_pdf(clean_latex)
                pdf_path = result.get("pdf_path")
                tex_path = result.get("tex_path")
            except Exception as e:
                logger.error(f"LaTeX compilation failed: {e}")

        return GeneratedCoverLetter(
            latex_content=clean_latex,
            pdf_path=pdf_path,
            tex_path=tex_path,
            key_points=key_points
        )

    def _build_generation_prompt(
        self,
        jd: JobDescription,
        profile: CandidateProfile,
        resume_summary: Optional[str]
    ) -> str:
        """Build the prompt for cover letter generation."""

        # Get top 2-3 most relevant projects
        top_projects = []
        for proj in profile.top_projects[:3]:
            top_projects.append({
                "name": proj.name,
                "description": proj.description[:200],
                "technologies": proj.technologies[:5],
                "key_achievement": proj.achievements[0] if proj.achievements else None
            })

        # Get key skills that match JD
        matching_skills = profile.jd_skill_matches[:5] if profile.jd_skill_matches else []

        return f"""Write a compelling cover letter for this job application.

ROLE: {jd.job_title} at {jd.company}
LOCATION: {jd.location or 'Not specified'}
EMPLOYMENT TYPE: {jd.employment_type or 'Full-time'}

JOB HIGHLIGHTS:
- Key Requirements: {', '.join(jd.required_skills[:5])}
- Responsibilities: {'; '.join(jd.responsibilities[:3]) if jd.responsibilities else 'Not specified'}

CANDIDATE'S KEY QUALIFICATIONS:
- Top Skills: {', '.join(matching_skills) if matching_skills else ', '.join(profile.primary_languages[:3])}
- Areas of Expertise: {', '.join(profile.areas_of_expertise[:3])}
- Specializations: {', '.join(profile.specializations[:2]) if profile.specializations else 'N/A'}

MOST RELEVANT PROJECTS TO HIGHLIGHT:
{self._format_projects(top_projects)}

{f'RESUME SUMMARY: {resume_summary[:500]}' if resume_summary else ''}

INSTRUCTIONS:
1. Write a 3-4 paragraph cover letter
2. Open with something memorable (not "I am writing to apply...")
3. Reference at least one specific project that demonstrates relevant skills
4. Show knowledge of the company/role (mention specific responsibilities)
5. Keep it under 400 words
6. Output in LaTeX letter format

Generate the cover letter in LaTeX format:"""

    def _format_projects(self, projects: List[Dict]) -> str:
        """Format projects for the prompt."""
        if not projects:
            return "No specific projects provided"

        formatted = []
        for i, proj in enumerate(projects, 1):
            formatted.append(f"""
Project {i}: {proj['name']}
- Description: {proj['description']}
- Technologies: {', '.join(proj['technologies'])}
- Achievement: {proj.get('key_achievement') or 'N/A'}
""")
        return "\n".join(formatted)

    def _clean_latex(self, latex_code: str) -> str:
        """Clean and format LaTeX cover letter."""
        # Remove markdown code blocks if present
        latex_code = re.sub(r'^```(?:latex|tex)?\s*', '', latex_code, flags=re.MULTILINE)
        latex_code = re.sub(r'\s*```$', '', latex_code, flags=re.MULTILINE)

        # Ensure basic document structure
        if r'\documentclass' not in latex_code:
            latex_code = self._wrap_in_letter_template(latex_code)

        return latex_code.strip()

    def _wrap_in_letter_template(self, content: str) -> str:
        """Wrap raw content in a LaTeX letter template."""
        return rf"""
\documentclass[11pt,a4paper]{{letter}}
\usepackage[utf8]{{inputenc}}
\usepackage[margin=1in]{{geometry}}
\usepackage{{hyperref}}

\begin{{document}}

\begin{{letter}}{{Hiring Manager}}

\opening{{Dear Hiring Manager,}}

{content}

\closing{{Sincerely,}}

\end{{letter}}

\end{{document}}
"""

    def _extract_key_points(self, latex_code: str) -> List[str]:
        """Extract key points mentioned in the cover letter."""
        key_points = []

        # Extract project names mentioned
        project_matches = re.findall(r'(?:project|built|developed|created)\s+["\']?(\w+(?:\s+\w+)?)["\']?', latex_code, re.IGNORECASE)
        for match in project_matches[:2]:
            key_points.append(f"Highlighted project: {match}")

        # Extract skills mentioned
        skill_patterns = [
            r'\b(Python|JavaScript|TypeScript|React|FastAPI|Django|Kubernetes|Docker|AWS|GCP)\b'
        ]
        for pattern in skill_patterns:
            matches = re.findall(pattern, latex_code, re.IGNORECASE)
            if matches:
                unique_skills = list(set(m.capitalize() for m in matches))[:3]
                key_points.append(f"Skills emphasized: {', '.join(unique_skills)}")
                break

        return key_points

    async def regenerate_with_feedback(
        self,
        current_letter: str,
        feedback: str,
        job_description: JobDescription
    ) -> GeneratedCoverLetter:
        """Regenerate cover letter based on feedback."""
        messages = [
            {
                "role": "user",
                "content": f"""Improve this cover letter based on feedback.

CURRENT LETTER:
{current_letter}

FEEDBACK:
{feedback}

TARGET ROLE: {job_description.job_title} at {job_description.company}

Output the improved cover letter in LaTeX format."""
            }
        ]

        latex_code = await self.call_llm(messages, max_tokens=2000, temperature=0.7)
        clean_latex = self._clean_latex(latex_code)

        return GeneratedCoverLetter(
            latex_content=clean_latex,
            key_points=self._extract_key_points(clean_latex)
        )
