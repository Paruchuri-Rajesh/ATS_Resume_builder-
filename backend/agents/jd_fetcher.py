"""
Job Description Fetcher Agent [HAIKU - CHEAP]

Fetches and parses job descriptions from URLs or raw text.
Uses Haiku model for cost efficiency as this is a simple extraction task.
"""

import logging
from typing import Dict, Any, Optional, Union

from anthropic import Anthropic, AsyncAnthropic

from backend.agents.base_agent import BaseAgent, AgentParseError
from backend.services.token_tracker import TokenTracker
from backend.models.schemas import JobDescription, JobInput

logger = logging.getLogger(__name__)


class JDFetcherAgent(BaseAgent):
    """
    Fetches and parses job descriptions.

    Model: HAIKU (CHEAP) - Simple extraction/parsing task, no deep reasoning needed.

    Capabilities:
    - Parse raw job description text
    - Handle URLs by working with scraped content
    - Extract structured information (skills, requirements, etc.)
    - Handle various job board formats
    """

    def __init__(
        self,
        client: Union[Anthropic, AsyncAnthropic],
        token_tracker: TokenTracker,
        scraper: Optional[Any] = None,
        google_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None
    ):
        """
        Initialize the JD Fetcher agent.

        Args:
            client: Anthropic API client
            token_tracker: Token usage tracker
            scraper: Optional URL scraper instance
            google_api_key: Google API key for Gemini models
            groq_api_key: Groq API key for fast inference
        """
        super().__init__(client, token_tracker, google_api_key, groq_api_key)
        self.scraper = scraper

        logger.info(f"JDFetcherAgent initialized with model: {self.model}")

    def get_system_prompt(self) -> str:
        """Return the system prompt for JD parsing."""
        return """You are a job description parser. Extract ALL technical skills and tools mentioned.

CRITICAL: You MUST extract as many skills as possible. Look for:
- Programming languages (Python, Java, SQL, R, etc.)
- Frameworks and libraries (TensorFlow, React, Spark, etc.)
- Tools and platforms (AWS, Docker, Snowflake, Tableau, etc.)
- Methodologies (Agile, CI/CD, ETL, etc.)
- Technical concepts (machine learning, data visualization, statistical analysis, etc.)

Extract these fields:
- job_title: The exact job title
- company: Company name
- location: Job location
- required_skills: ALL technical skills, tools, languages, and concepts mentioned in requirements. MUST be a non-empty list - extract at least 5-10 skills. NEVER return null.
- preferred_skills: Nice-to-have skills. Return empty list [] if none found. NEVER return null.
- responsibilities: Key responsibilities as list of strings. NEVER return null.
- qualifications: Education and experience (string or null)
- salary_range: If mentioned, otherwise null
- employment_type: Full-time, part-time, contract, internship

RULES:
- required_skills and preferred_skills MUST be arrays, NEVER null
- If you can't distinguish required vs preferred, put ALL skills in required_skills
- Extract EVERY technology, tool, skill, and concept mentioned anywhere in the JD
- Output valid JSON only, no explanations

Example output:
{
  "job_title": "Data Engineer",
  "company": "Google",
  "location": "Mountain View, CA",
  "required_skills": ["Python", "SQL", "Apache Spark", "AWS", "ETL", "data pipelines", "Snowflake", "Airflow"],
  "preferred_skills": ["Kubernetes", "Terraform", "dbt"],
  "responsibilities": ["Design data pipelines", "Optimize query performance"],
  "qualifications": "BS in Computer Science, 2+ years experience",
  "salary_range": null,
  "employment_type": "Full-time"
}"""

    async def execute(
        self,
        url: Optional[str] = None,
        raw_text: Optional[str] = None,
        job_input: Optional[JobInput] = None
    ) -> JobDescription:
        """
        Execute JD fetching and parsing.

        Args:
            url: URL to fetch job description from
            raw_text: Raw job description text
            job_input: JobInput model with URL and/or description

        Returns:
            Parsed JobDescription model
        """
        # Get the raw JD text
        jd_text = await self._get_jd_text(url, raw_text, job_input)

        if not jd_text:
            raise AgentParseError(
                self.agent_name,
                "No job description text available",
                {"url": url, "has_raw_text": bool(raw_text)}
            )

        # Truncate to avoid excessive tokens
        jd_text = self._truncate_text(jd_text, 8000)

        # Parse with LLM
        messages = [
            {
                "role": "user",
                "content": f"Parse this job description into structured JSON:\n\n{jd_text}"
            }
        ]

        result = await self.call_llm(messages, max_tokens=2000, temperature=0.3)

        # Parse the JSON response
        parsed = self._parse_json(result)

        if not parsed:
            raise AgentParseError(
                self.agent_name,
                "Failed to parse LLM response as JSON",
                {"response_preview": result[:200]}
            )

        # Ensure lists are never None (Groq often returns null)
        required_skills = parsed.get("required_skills") or []
        preferred_skills = parsed.get("preferred_skills") or []
        responsibilities = parsed.get("responsibilities") or []

        logger.info(
            f"JD parsed: {parsed.get('job_title')} at {parsed.get('company')} | "
            f"Required skills: {len(required_skills)} | Preferred: {len(preferred_skills)}"
        )

        # Create JobDescription model
        return JobDescription(
            job_title=parsed.get("job_title", "Unknown"),
            company=parsed.get("company", self._extract_company(job_input)),
            location=parsed.get("location"),
            required_skills=required_skills,
            preferred_skills=preferred_skills,
            responsibilities=responsibilities,
            qualifications=parsed.get("qualifications"),
            salary_range=parsed.get("salary_range"),
            employment_type=parsed.get("employment_type"),
            raw_text=jd_text,
            source_url=url or (job_input.job_url if job_input else None)
        )

    async def _get_jd_text(
        self,
        url: Optional[str],
        raw_text: Optional[str],
        job_input: Optional[JobInput]
    ) -> str:
        """Get the raw job description text from various sources."""

        # Priority 1: Direct raw text
        if raw_text:
            return raw_text

        # Priority 2: JobInput model
        if job_input:
            if job_input.job_description:
                return job_input.job_description
            if job_input.job_url and self.scraper:
                return await self._scrape_url(job_input.job_url)

        # Priority 3: Direct URL
        if url and self.scraper:
            return await self._scrape_url(url)

        return ""

    async def _scrape_url(self, url: str) -> str:
        """Scrape job description from URL."""
        if not self.scraper:
            logger.warning(f"No scraper available, cannot fetch URL: {url}")
            return ""

        try:
            return await self.scraper.fetch(url)
        except Exception as e:
            logger.error(f"Failed to scrape URL {url}: {e}")
            return ""

    def _extract_company(self, job_input: Optional[JobInput]) -> str:
        """Extract company name from job input."""
        if job_input and job_input.company_name:
            return job_input.company_name
        return "Unknown Company"

    async def validate_jd(self, jd: JobDescription) -> Dict[str, Any]:
        """
        Validate the completeness of a parsed job description.

        Returns:
            Dictionary with validation results
        """
        issues = []

        if jd.job_title == "Unknown":
            issues.append("Missing job title")
        if jd.company == "Unknown Company":
            issues.append("Missing company name")
        if not jd.required_skills:
            issues.append("No required skills extracted")
        if not jd.responsibilities:
            issues.append("No responsibilities extracted")

        return {
            "is_valid": len(issues) == 0,
            "completeness_score": 1 - (len(issues) / 5),
            "issues": issues
        }
