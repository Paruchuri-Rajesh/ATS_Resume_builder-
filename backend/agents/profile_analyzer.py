"""
Profile Analyzer Agent [GEMINI FLASH]

Analyzes candidate profile from PDF to extract skills, projects, and achievements.
Matches them against job requirements for ATS optimization.
"""

import logging
from typing import Dict, Any, List, Optional, Union

from anthropic import Anthropic, AsyncAnthropic

from backend.agents.base_agent import BaseAgent, AgentParseError, AgentExecutionError
from backend.services.token_tracker import TokenTracker
from backend.models.schemas import (
    CandidateProfile,
    TechnicalSkill,
    ProjectHighlight,
    JobDescription,
)

logger = logging.getLogger(__name__)


class ProfileAnalyzerAgent(BaseAgent):
    """
    Analyzes candidate profile from PDF content to build ATS-optimized profiles.

    Model: GEMINI FLASH - Fast analysis of PDF content and JD matching.

    Capabilities:
    - Parse PDF content to extract projects, skills, experience
    - Match skills to job requirements for ATS optimization
    - Select top 3 most relevant projects for the target role
    - Score relevance of each project to the job description
    """

    def __init__(
        self,
        client: Union[Anthropic, AsyncAnthropic],
        token_tracker: TokenTracker,
        github_mcp: Optional[Any] = None,  # Kept for backward compatibility
        google_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None,
    ):
        """
        Initialize the Profile Analyzer agent.

        Args:
            client: Anthropic API client
            token_tracker: Token usage tracker
            github_mcp: GitHub MCP client (deprecated, not used)
            google_api_key: Google API key for Gemini models
            groq_api_key: Groq API key for fast inference
        """
        super().__init__(client, token_tracker, google_api_key, groq_api_key)
        logger.info(f"ProfileAnalyzerAgent initialized with model: {self.model}")

    def get_system_prompt(self) -> str:
        """Return the system prompt for profile analysis from PDF."""
        return """You are an expert ATS resume optimizer and profile analyzer.

Your task is to analyze a candidate's resume/portfolio PDF content and match it against a job description to create an ATS-optimized profile.

CRITICAL: Select ONLY the top 3 most relevant projects that best match the job requirements.

Analyze and extract:

1. **Technical Skills** (from the PDF content)
   - Languages: Programming languages mentioned
   - Frameworks: Web frameworks, ML libraries, etc.
   - Tools: DevOps, databases, cloud services
   - Match each skill against job requirements

2. **Top 3 Projects** (MOST RELEVANT to the job)
   - Name and description
   - Technologies used (match to JD keywords!)
   - Quantifiable achievements with numbers/percentages
   - Why this project is relevant to the target role
   - Relevance score (0-1)

3. **Experience Highlights**
   - Key achievements with metrics
   - Skills demonstrated
   - Match to job requirements

4. **ATS Keyword Matching**
   - Keywords from JD that appear in candidate's profile
   - Keywords that should be emphasized
   - Skills gap analysis

Output ONLY valid JSON:
{
  "technical_skills": [
    {"name": "Python", "category": "language", "proficiency": "expert", "jd_match": true}
  ],
  "primary_languages": ["Python", "JavaScript"],
  "frameworks": ["FastAPI", "React", "TensorFlow"],
  "tools": ["Docker", "AWS", "PostgreSQL"],
  "top_projects": [
    {
      "name": "Project Name",
      "description": "Clear, ATS-friendly description",
      "technologies": ["Python", "FastAPI", "PostgreSQL"],
      "achievements": ["Achieved 96% accuracy", "Reduced latency by 60%"],
      "relevance_score": 0.95,
      "why_relevant": "Directly matches ML Engineer requirements"
    }
  ],
  "experience_highlights": [
    {
      "title": "Role/Achievement",
      "description": "What was accomplished",
      "metrics": ["25% improvement", "10K+ users"],
      "skills_used": ["Python", "ML"]
    }
  ],
  "jd_keywords_matched": ["Python", "Machine Learning", "API"],
  "keywords_to_emphasize": ["TensorFlow", "AWS"],
  "ats_optimization_notes": "Focus on ML keywords, quantify achievements"
}"""

    async def execute(
        self,
        job_description: JobDescription,
        github_username: str = None,  # Deprecated
        repos_data: Optional[List[Dict]] = None,  # Deprecated
        pdf_content: Optional[Dict[str, Any]] = None
    ) -> CandidateProfile:
        """
        Analyze profile from PDF content for a specific job.

        Args:
            job_description: The target job description
            github_username: Deprecated - not used
            repos_data: Deprecated - not used
            pdf_content: Parsed PDF content with projects, skills, experience

        Returns:
            CandidateProfile with top 3 projects and matched skills
        """
        if not pdf_content:
            raise AgentExecutionError(
                self.agent_name,
                "No PDF content provided. Please upload your master resume PDF first.",
                {}
            )

        logger.info(f"Analyzing PDF profile for: {job_description.job_title} at {job_description.company}")

        # Build the analysis prompt
        prompt = self._build_pdf_analysis_prompt(job_description, pdf_content)

        messages = [{"role": "user", "content": prompt}]

        # Call LLM for analysis
        result = await self.call_llm(messages, max_tokens=4000, temperature=0.3)

        # Parse and build profile
        parsed = self._parse_json(result)

        if not parsed:
            raise AgentParseError(
                self.agent_name,
                "Failed to parse profile analysis",
                {"response_preview": result[:300]}
            )

        return self._build_profile_from_pdf(parsed, job_description)

    def _build_pdf_analysis_prompt(
        self,
        jd: JobDescription,
        pdf_content: Dict[str, Any]
    ) -> str:
        """Build prompt for PDF-based profile analysis."""

        # Format JD requirements
        jd_section = f"""TARGET ROLE: {jd.job_title} at {jd.company}

JOB REQUIREMENTS:
- Required Skills: {', '.join(jd.required_skills) if jd.required_skills else 'Not specified'}
- Preferred Skills: {', '.join(jd.preferred_skills) if jd.preferred_skills else 'Not specified'}
- Responsibilities: {'; '.join(jd.responsibilities[:5]) if jd.responsibilities else 'Not specified'}
- Qualifications: {jd.qualifications or 'Not specified'}

JOB DESCRIPTION KEYWORDS TO MATCH:
{', '.join(jd.required_skills + jd.preferred_skills) if jd.required_skills or jd.preferred_skills else 'Extract from responsibilities'}
"""

        # Format PDF content
        pdf_section = "CANDIDATE'S RESUME/PORTFOLIO CONTENT:\n\n"

        # Add raw text
        if pdf_content.get("raw_text"):
            pdf_section += f"FULL CONTENT:\n{pdf_content['raw_text'][:8000]}\n\n"

        # Add parsed sections if available
        if pdf_content.get("sections"):
            for section_name, content in pdf_content["sections"].items():
                pdf_section += f"\n{section_name.upper()}:\n{content[:2000]}\n"

        # Add extracted projects
        if pdf_content.get("projects"):
            pdf_section += "\nPARSED PROJECTS:\n"
            for proj in pdf_content["projects"]:
                pdf_section += f"- {proj.get('title', 'Untitled')}: {proj.get('description', '')[:500]}\n"
                if proj.get('technologies'):
                    pdf_section += f"  Technologies: {', '.join(proj['technologies'])}\n"

        # Add experience
        if pdf_content.get("experience"):
            pdf_section += "\nPARSED EXPERIENCE:\n"
            for exp in pdf_content["experience"]:
                pdf_section += f"- {exp.get('title', '')}: {exp.get('dates', '')}\n"

        # Add skills
        if pdf_content.get("skills"):
            pdf_section += "\nPARSED SKILLS:\n"
            for category, skills in pdf_content["skills"].items():
                if skills:
                    pdf_section += f"- {category}: {', '.join(skills)}\n"

        return f"""Analyze this candidate's profile and select the TOP 3 MOST RELEVANT projects for the target job.

{jd_section}

{pdf_section}

CRITICAL INSTRUCTIONS:
1. Select ONLY 3 projects that BEST match the job requirements
2. Score each project's relevance (0-1) based on technology and skill match
3. Rewrite project descriptions to include JD keywords naturally
4. Quantify ALL achievements with numbers, percentages, or metrics
5. Prioritize projects with technologies mentioned in the job description

Output ONLY valid JSON. Start with {{ and end with }}."""

    def _build_profile_from_pdf(
        self,
        parsed: Dict,
        jd: JobDescription
    ) -> CandidateProfile:
        """Build CandidateProfile from parsed PDF analysis."""

        # Build technical skills
        technical_skills = []
        for skill_data in parsed.get("technical_skills", []):
            if isinstance(skill_data, dict):
                technical_skills.append(TechnicalSkill(
                    name=skill_data.get("name", ""),
                    category=skill_data.get("category", "other"),
                    proficiency=skill_data.get("proficiency"),
                    projects_used=skill_data.get("projects_used", [])
                ))

        # Build project highlights (TOP 3 ONLY)
        top_projects = []
        for proj_data in parsed.get("top_projects", [])[:3]:  # LIMIT TO 3
            if isinstance(proj_data, dict):
                top_projects.append(ProjectHighlight(
                    name=proj_data.get("name", ""),
                    description=proj_data.get("description", ""),
                    technologies=proj_data.get("technologies", []),
                    achievements=proj_data.get("achievements", []),
                    relevance_score=proj_data.get("relevance_score", 0.5)
                ))

        # Sort by relevance and ensure only top 3
        top_projects = sorted(
            top_projects,
            key=lambda p: p.relevance_score or 0,
            reverse=True
        )[:3]

        return CandidateProfile(
            github_username="pdf_profile",  # Placeholder
            technical_skills=technical_skills,
            primary_languages=parsed.get("primary_languages", []),
            frameworks=parsed.get("frameworks", []),
            tools=parsed.get("tools", []),
            top_projects=top_projects,
            areas_of_expertise=parsed.get("areas_of_expertise", []),
            specializations=parsed.get("specializations", []),
            jd_skill_matches=parsed.get("jd_keywords_matched", []),
            jd_relevance_summary=parsed.get("ats_optimization_notes", "")
        )
