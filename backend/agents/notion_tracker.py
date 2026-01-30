"""
Notion Tracker Agent [HAIKU - CHEAP]

Tracks job applications in a Notion database.
Uses Haiku model for simple CRUD operations.

WHY HAIKU: This agent:
- Does simple data formatting
- Makes straightforward API calls
- Requires no complex reasoning
- Just creates/updates database entries
"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional, Union

from anthropic import Anthropic, AsyncAnthropic

from backend.agents.base_agent import BaseAgent, AgentExecutionError
from backend.services.token_tracker import TokenTracker
from backend.models.schemas import (
    JobDescription,
    NotionPageProperties,
    NotionEntry
)

logger = logging.getLogger(__name__)


class NotionTrackerAgent(BaseAgent):
    """
    Tracks job applications in Notion.

    Model: HAIKU (CHEAP) - Simple CRUD operations, no reasoning needed.

    Capabilities:
    - Create new application entries in Notion
    - Update existing entries (status changes)
    - Format job data for Notion
    - Generate brief JD summaries
    """

    def __init__(
        self,
        client: Union[Anthropic, AsyncAnthropic],
        token_tracker: TokenTracker,
        notion_mcp: Optional[Any] = None,
        database_id: Optional[str] = None,
        google_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None
    ):
        """
        Initialize the Notion Tracker agent.

        Args:
            client: Anthropic API client
            token_tracker: Token usage tracker
            notion_mcp: Notion MCP client
            database_id: Notion database ID for tracking
            google_api_key: Google API key for Gemini models
            groq_api_key: Groq API key for fast inference
        """
        super().__init__(client, token_tracker, google_api_key, groq_api_key)
        self.notion_mcp = notion_mcp
        self.database_id = database_id

        logger.info(f"NotionTrackerAgent initialized with model: {self.model}")

    def get_system_prompt(self) -> str:
        """Return the system prompt for Notion data formatting."""
        return """You are a data entry assistant for job application tracking.

Your task is to format application data for entry into a Notion database.

Required Fields (output as JSON):
- company: Company name (string)
- role: Job title (string)
- status: Application status (default: "Applied")
- date_applied: Today's date in YYYY-MM-DD format
- jd_summary: 2-3 sentence summary of the job requirements
- notes: Relevant notes about the application or match quality

Guidelines:
- Keep JD summary concise (2-3 sentences max)
- Focus on key requirements and must-haves
- Add helpful notes about follow-up or match quality
- Output valid JSON only

Example output:
{
  "company": "Google",
  "role": "Software Engineer",
  "status": "Applied",
  "date_applied": "2025-01-25",
  "jd_summary": "Full-stack role focusing on cloud infrastructure. Requires 3+ years Python/Go experience and Kubernetes knowledge. Team works on high-scale systems.",
  "notes": "Strong match with cloud projects. Follow up in 1 week."
}"""

    async def execute(
        self,
        job_description: JobDescription,
        resume_path: Optional[str] = None,
        cover_letter_path: Optional[str] = None,
        match_quality: Optional[str] = None,
        source_url: Optional[str] = None
    ) -> NotionEntry:
        """
        Create a Notion entry for a job application.

        Args:
            job_description: The job description
            resume_path: Path to generated resume
            cover_letter_path: Path to generated cover letter
            match_quality: Optional assessment of match quality
            source_url: URL where the job was found

        Returns:
            NotionEntry with page ID and URL
        """
        logger.info(f"Creating Notion entry for {job_description.job_title} at {job_description.company}")

        # Use source_url from job_description if not provided directly
        job_url = source_url or job_description.source_url

        # Format the data using LLM
        properties = await self._format_entry_data(
            job_description,
            resume_path,
            cover_letter_path,
            match_quality,
            job_url
        )

        # Create the Notion page
        if self.notion_mcp and self.database_id:
            try:
                result = await self._create_notion_page(properties)
                return result
            except Exception as e:
                logger.error(f"Failed to create Notion page: {e}")
                raise AgentExecutionError(
                    self.agent_name,
                    f"Failed to create Notion page: {str(e)}",
                    {"company": job_description.company, "role": job_description.job_title}
                )
        else:
            # Return a placeholder entry if Notion is not configured
            logger.warning("Notion MCP not configured, returning placeholder entry")
            return NotionEntry(
                page_id="placeholder",
                page_url="",
                properties=properties
            )

    async def _format_entry_data(
        self,
        jd: JobDescription,
        resume_path: Optional[str],
        cover_letter_path: Optional[str],
        match_quality: Optional[str],
        job_url: Optional[str] = None
    ) -> NotionPageProperties:
        """Format job data for Notion entry using LLM."""

        # Prepare truncated JD for summarization
        jd_text = jd.raw_text[:1500] if jd.raw_text else self._format_jd_brief(jd)

        messages = [
            {
                "role": "user",
                "content": f"""Format this job application for Notion entry.

Company: {jd.company}
Role: {jd.job_title}
Location: {jd.location or 'Not specified'}

Job Description:
{jd_text}

Required Skills: {', '.join(jd.required_skills[:10]) if jd.required_skills else 'Not specified'}
{f'Match Assessment: {match_quality}' if match_quality else ''}

Create a brief JD summary (2-3 sentences) and suggest notes.
Output as JSON with: company, role, status, date_applied, jd_summary, notes"""
            }
        ]

        result = await self.call_llm(messages, max_tokens=500, temperature=0.3)
        parsed = self._parse_json(result)

        # Build properties with defaults
        today = datetime.now().strftime("%Y-%m-%d")

        return NotionPageProperties(
            company=parsed.get("company", jd.company),
            role=parsed.get("role", jd.job_title),
            status=parsed.get("status", "Applied"),
            date_applied=parsed.get("date_applied", today),
            job_url=job_url,
            resume_link=resume_path,
            cover_letter_link=cover_letter_path,
            jd_summary=parsed.get("jd_summary", self._generate_fallback_summary(jd)),
            notes=parsed.get("notes", "")
        )

    def _format_jd_brief(self, jd: JobDescription) -> str:
        """Format JD into brief text for summarization."""
        parts = [
            f"Role: {jd.job_title}",
            f"Company: {jd.company}",
        ]

        if jd.required_skills:
            parts.append(f"Required: {', '.join(jd.required_skills[:5])}")

        if jd.responsibilities:
            parts.append(f"Responsibilities: {'; '.join(jd.responsibilities[:3])}")

        if jd.qualifications:
            parts.append(f"Qualifications: {jd.qualifications[:200]}")

        return "\n".join(parts)

    def _generate_fallback_summary(self, jd: JobDescription) -> str:
        """Generate a simple fallback summary if LLM parsing fails."""
        summary = f"{jd.job_title} role at {jd.company}."

        if jd.required_skills:
            skills = ", ".join(jd.required_skills[:3])
            summary += f" Requires {skills}."

        if jd.location:
            summary += f" Location: {jd.location}."

        return summary

    async def _create_notion_page(self, properties: NotionPageProperties) -> NotionEntry:
        """Create a Notion page via MCP."""
        # Build Notion properties format
        notion_properties = {
            "Company": {"title": [{"text": {"content": properties.company}}]},
            "Role": {"rich_text": [{"text": {"content": properties.role}}]},
            "Status": {"select": {"name": properties.status}},
            "Date Applied": {"date": {"start": properties.date_applied}},
        }

        if properties.jd_summary:
            notion_properties["JD Summary"] = {"rich_text": [{"text": {"content": properties.jd_summary}}]}

        if properties.job_url:
            notion_properties["Job URL"] = {"url": properties.job_url}

        if properties.resume_link:
            notion_properties["Resume"] = {"url": properties.resume_link}

        if properties.cover_letter_link:
            notion_properties["Cover Letter"] = {"url": properties.cover_letter_link}

        if properties.notes:
            notion_properties["Notes"] = {"rich_text": [{"text": {"content": properties.notes}}]}

        # Create page via MCP
        result = await self.notion_mcp.create_page(
            database_id=self.database_id,
            properties=notion_properties
        )

        return NotionEntry(
            page_id=result.get("id", ""),
            page_url=result.get("url", ""),
            properties=properties
        )

    async def update_status(
        self,
        page_id: str,
        new_status: str,
        notes: Optional[str] = None
    ) -> bool:
        """Update the status of an existing application."""
        if not self.notion_mcp:
            logger.warning("Notion MCP not configured, cannot update status")
            return False

        try:
            properties = {
                "Status": {"select": {"name": new_status}}
            }

            if notes:
                properties["Notes"] = {"rich_text": [{"text": {"content": notes}}]}

            await self.notion_mcp.update_page(
                page_id=page_id,
                properties=properties
            )
            return True

        except Exception as e:
            logger.error(f"Failed to update Notion page {page_id}: {e}")
            return False

    async def get_applications(
        self,
        status_filter: Optional[str] = None,
        limit: int = 100
    ) -> list:
        """Get applications from Notion database."""
        if not self.notion_mcp or not self.database_id:
            return []

        try:
            filters = None
            if status_filter:
                filters = {
                    "property": "Status",
                    "select": {"equals": status_filter}
                }

            results = await self.notion_mcp.query_database(
                database_id=self.database_id,
                filter=filters,
                page_size=limit
            )

            return results.get("results", [])

        except Exception as e:
            logger.error(f"Failed to query Notion database: {e}")
            return []
