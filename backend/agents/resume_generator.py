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
        return """You are an expert ATS resume writer specializing in creating resumes that achieve 95-97%+ ATS compatibility scores.

=== ATS OPTIMIZATION STRATEGY ===

1. SKILLS GAP ANALYSIS (Before Writing):
   - Identify top 5 key skills/responsibilities from JD that are critical
   - For each missing skill, find transferable experience to highlight
   - Prioritize skills that appear multiple times in the JD

2. PROFESSIONAL SUMMARY (4-5 sentences):
   - Opening: Role title + years of experience + core expertise area
   - Sentence 2-3: Highlight 2-3 major achievements with metrics that align with JD
   - Sentence 4: Incorporate 3-4 key JD terms NATURALLY (not as a list)
   - Closing: Forward-looking statement about contributing to the company
   - Example: "Seasoned ML engineer with 3+ years building production AI systems. Delivered reinforcement-learning system that boosted decision-making accuracy by 15% and built forecasting pipeline achieving 96% accuracy. Skilled in Python, TensorFlow, and cloud-native deployment. Ready to apply this expertise to develop high-impact solutions."

3. TAILORED BULLET POINTS (Critical for ATS):
   - Start EVERY bullet with strong action verb (Built, Engineered, Designed, Implemented, Optimized, Led, Created, Developed, Architected)
   - Incorporate JD keywords NATURALLY in context - NOT as keyword lists
   - QUANTIFY achievements: percentages, dollar amounts, user counts, latency improvements, accuracy metrics
   - Formula: [Action Verb] + [What] + [using Technology/Method from JD] + [Quantified Result]
   - Example: "Engineered end-to-end ML pipeline using Python and TensorFlow, processing 50K+ daily data points with 96% forecasting accuracy"
   - Limit: 4-6 bullets per role, each under 2 lines

4. KEYWORD INTEGRATION RULES:
   - Include JD keywords IN CONTEXT within sentences, not standalone lists
   - Each required skill should appear 2+ times (Skills section + Experience/Projects)
   - Use the EXACT phrases from JD (e.g., "statistical analysis" not "stats")
   - Soft skills like "collaboration" and "self-direction" should be demonstrated through achievements, not stated

5. CONSISTENT FORMATTING:
   - Bold job titles and project names
   - Use standard fonts (the LaTeX template handles this)
   - Standard section headers: Summary, Education, Technical Skills, Experience, Projects
   - Dates right-aligned, consistent format (Mon YYYY or Mon YYYY -- Mon YYYY)

6. RED FLAG HANDLING:
   - Employment gaps: Address subtly by emphasizing projects/learning during gaps
   - Career transitions: Highlight transferable skills and relevant projects
   - Short tenures: Focus on impact and achievements, not duration

=== STRICT 1-PAGE FORMATTING ===
- 10-11pt font, 0.4-0.5in margins
- Summary: 4-5 sentences, 2-3 lines
- Education: 1 entry, compact
- Technical Skills: 3 categories with ALL JD skills
- Experience: 2 roles MAX, 4-6 bullets each
- Projects: 3 projects, 2-3 bullets each

=== LATEX TEMPLATE COMMANDS ===
Use EXACTLY these custom commands from the reference template:
- \\resumeSubheading{Title}{Date}{Subtitle}{Location}
- \\resumeProjectHeading{\\textbf{Project Name}}{Date}
- \\resumeItem{content}
- \\resumeSubHeadingListStart / \\resumeSubHeadingListEnd
- \\resumeItemListStart / \\resumeItemListEnd

=== LATEX RULES ===
1. Follow the reference resume template structure EXACTLY
2. Escape: % -> \\%, & -> \\&, $ -> \\$, # -> \\#, _ -> \\_
3. Use $|$ for pipe separators in header
4. Output ONLY valid LaTeX code - no markdown, no explanations"""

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
        """Return a default LaTeX template matching reference_resume.tex format."""
        return r"""
\documentclass[letterpaper,11pt]{article}

\usepackage[empty]{fullpage}
\usepackage{titlesec}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\usepackage{fancyhdr}
\usepackage[english]{babel}
\usepackage{tabularx}
\usepackage{xcolor}

% Page setup
\pagestyle{fancy}
\fancyhf{}
\fancyfoot{}
\renewcommand{\headrulewidth}{0pt}
\renewcommand{\footrulewidth}{0pt}

% Margins
\addtolength{\oddsidemargin}{-0.6in}
\addtolength{\evensidemargin}{-0.6in}
\addtolength{\textwidth}{1.2in}
\addtolength{\topmargin}{-.7in}
\addtolength{\textheight}{1.4in}

\urlstyle{same}

\raggedbottom
\raggedright
\setlength{\tabcolsep}{0in}

% Section formatting
\titleformat{\section}{
  \vspace{-8pt}\scshape\raggedright\large
}{}{0em}{}[\color{black}\titlerule \vspace{-6pt}]

% Custom commands
\newcommand{\resumeItem}[1]{
  \item\small{
    {#1 \vspace{-2pt}}
  }
}

\newcommand{\resumeSubheading}[4]{
  \vspace{-2pt}\item
    \begin{tabular*}{0.97\textwidth}[t]{l@{\extracolsep{\fill}}r}
      \textbf{#1} & #2 \\
      \textit{\small#3} & \textit{\small #4} \\
    \end{tabular*}\vspace{-9pt}
}

\newcommand{\resumeProjectHeading}[2]{
    \item
    \begin{tabular*}{0.97\textwidth}{l@{\extracolsep{\fill}}r}
      \small#1 & #2 \\
    \end{tabular*}\vspace{-9pt}
}

\newcommand{\resumeSubItem}[1]{\resumeItem{#1}\vspace{-4pt}}

\renewcommand\labelitemii{$\vcenter{\hbox{\tiny$\bullet$}}$}

\newcommand{\resumeSubHeadingListStart}{\begin{itemize}[leftmargin=0.15in, label={}]}
\newcommand{\resumeSubHeadingListEnd}{\end{itemize}}
\newcommand{\resumeItemListStart}{\begin{itemize}}
\newcommand{\resumeItemListEnd}{\end{itemize}\vspace{-7pt}}

\begin{document}

% Header
\begin{center}
    \textbf{\Huge \scshape CANDIDATE NAME} \\ \vspace{0pt}
    \small 000-000-0000 $|$
    \href{mailto:email@example.com}{email@example.com} $|$
    \href{https://linkedin.com/in/profile}{linkedin.com/in/profile} $|$
    \href{https://github.com/username}{github.com/username}
\end{center}
\vspace{-10pt}

% Summary
\section{Summary}
\small{4-5 sentence professional summary highlighting experience, achievements with metrics, key skills from JD naturally incorporated, and forward-looking contribution statement.}

% Education
\section{Education}
  \resumeSubHeadingListStart
    \resumeSubheading
      {University Name}{Graduation Date}
      {Degree, Major}{}
  \resumeSubHeadingListEnd

% Technical Skills
\section{Technical Skills}
 \begin{itemize}[leftmargin=0.15in, label={}]
    \small{\item{
     \textbf{Languages \& Databases}{: Python, Java, SQL, JavaScript, etc.} \\
     \textbf{ML/AI \& Data Engineering}{: TensorFlow, PyTorch, Scikit-learn, etc.} \\
     \textbf{Tools \& Platforms}{: Docker, AWS, Git, etc.}
    }}
 \end{itemize}

% Experience
\section{Experience}
  \resumeSubHeadingListStart

    \resumeSubheading
      {Job Title}{Date Range}
      {Company Name}{Location}
      \resumeItemListStart
        \resumeItem{Action verb + achievement using JD technology + quantified result (e.g., improved X by 25\%).}
        \resumeItem{Action verb + built/designed + JD keyword in context + metric.}
        \resumeItem{Action verb + implemented + technology from JD + scale/impact.}
      \resumeItemListEnd

  \resumeSubHeadingListEnd

% Projects
\section{Projects}
    \resumeSubHeadingListStart

      \resumeProjectHeading
          {\textbf{Project Name}}{Date Range}
          \resumeItemListStart
            \resumeItem{Description with JD-relevant technologies and quantified impact.}
            \resumeItem{Technical details using keywords from job description naturally.}
          \resumeItemListEnd

    \resumeSubHeadingListEnd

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
=== REFERENCE RESUME (YOUR PRIMARY SOURCE) ===
{reference_resume}

=== CRITICAL INSTRUCTIONS FOR USING REFERENCE RESUME ===

1. PRESERVE EXACTLY from reference:
   - Candidate's name, phone, email, LinkedIn, GitHub
   - Education details (university, degree, graduation date)
   - Work experience entries (companies, titles, dates, locations)
   - Core project structure and dates

2. ADAPT for TARGET JD:
   a) SUMMARY: Rewrite the 4-5 sentence summary to:
      - Highlight experience most relevant to "{jd.job_title}"
      - Incorporate 3-4 JD keywords naturally: {', '.join(jd.required_skills[:4])}
      - End with forward-looking statement about contributing to {jd.company}

   b) TECHNICAL SKILLS: Reorder to show JD-required skills FIRST:
      - Put these at the front: {', '.join(jd.required_skills[:8])}
      - Keep candidate's other relevant skills after

   c) EXPERIENCE BULLETS: Rewrite each bullet to:
      - Start with strong action verb
      - Incorporate JD keywords IN CONTEXT (not as lists)
      - Keep all quantified metrics from reference
      - Each bullet should subtly address a JD requirement

   d) PROJECTS: Select/emphasize projects that best match JD:
      - Prioritize projects using: {', '.join(jd.required_skills[:5])}
      - Rewrite descriptions to highlight JD-relevant technologies
      - Keep quantified achievements

3. ATS KEYWORD PLACEMENT:
   - Skills section: List ALL JD required skills verbatim
   - Summary: Include 3-4 top JD keywords naturally
   - Each Experience bullet: Include at least 1 JD keyword in context
   - Each Project bullet: Include at least 1 JD technology

4. FORMATTING RULES:
   - Use EXACT same LaTeX structure as reference resume
   - Keep \\resumeSubheading, \\resumeItem, \\resumeProjectHeading commands
   - Maintain consistent date formatting (Mon YYYY)
   - Bold job titles and project names
"""

        return f"""Generate an ATS-optimized resume in LaTeX format that will score 95-97% on ATS systems.

=== TARGET ROLE ===
Position: {jd.job_title}
Company: {jd.company}
Location: {jd.location or 'Not specified'}

=== JOB REQUIREMENTS (MUST INCLUDE ALL IN RESUME) ===
Required Skills (include ALL verbatim): {', '.join(jd.required_skills)}
Preferred Skills (include as many as possible): {', '.join(jd.preferred_skills)}
Key Responsibilities: {'; '.join(jd.responsibilities[:5])}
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

=== CRITICAL ATS OPTIMIZATION INSTRUCTIONS ===

1. SUMMARY (4-5 sentences, engaging, keyword-rich):
   - Start with role + experience level + core expertise
   - Include 2-3 quantified achievements from reference resume
   - Naturally incorporate these JD terms: {', '.join(jd.required_skills[:4])}
   - End with forward-looking contribution statement

2. TECHNICAL SKILLS (ATS goldmine - list ALL JD skills):
   - Category 1: Languages & Databases - prioritize JD-required ones first
   - Category 2: ML/AI & Frameworks - include ALL from JD
   - Category 3: Tools & Platforms - match JD technologies

3. EXPERIENCE BULLETS (4-6 per role, action verb + context + metric):
   - EVERY bullet starts with strong action verb
   - Include JD keywords NATURALLY in sentences, not as lists
   - Keep ALL quantified metrics from reference (%, $, users, accuracy)
   - Formula: [Verb] + [What] + [using JD technology] + [quantified result]

4. PROJECT BULLETS (2-3 per project):
   - Highlight technologies matching JD: {', '.join(jd.required_skills[:6])}
   - Include scale/impact metrics
   - Demonstrate JD-relevant skills in action

5. LATEX FORMATTING:
   - Use EXACT structure from reference resume template
   - Keep \\resumeSubheading, \\resumeItem, \\resumeProjectHeading
   - Escape: % -> \\%, & -> \\&, $ -> \\$, # -> \\#, _ -> \\_
   - Output ONLY compilable LaTeX code - NO markdown, NO explanations

Generate the complete LaTeX resume now (start with \\documentclass):"""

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
