"""
Orchestrator Agent

Coordinates all agents in the resume generation pipeline.
Uses PDF content for profile analysis (no GitHub).

Simplified Pipeline (3 steps):
1. JD Fetcher → Scrape and parse job description with rtrvr.ai
2. Profile Analyzer → Analyze PDF content, select top 3 projects
3. Resume Generator → Generate 1-page ATS-optimized resume
"""

import logging
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, Union, AsyncGenerator

from anthropic import Anthropic, AsyncAnthropic

from backend.agents.base_agent import BaseAgent, AgentExecutionError
from backend.agents.jd_fetcher import JDFetcherAgent
from backend.agents.profile_analyzer import ProfileAnalyzerAgent
from backend.agents.resume_generator import ResumeGeneratorAgent
from backend.agents.notion_tracker import NotionTrackerAgent
from backend.services.token_tracker import TokenTracker
from backend.models.schemas import (
    JobInput,
    JobDescription,
    CandidateProfile,
    ProcessingProgress,
    AgentStep,
    ModelTier,
)

logger = logging.getLogger(__name__)


class OrchestratorAgent(BaseAgent):
    """
    Coordinates all agents in the resume generation pipeline.

    Simplified PDF-based Flow (3 steps only):
    1. JD Fetcher [GEMINI FLASH] → Scrape & parse job description via rtrvr.ai
    2. Profile Analyzer [GEMINI FLASH] → Analyze PDF, select top 3 projects
    3. Resume Generator [CLAUDE SONNET] → Generate 1-page ATS resume
    """

    def __init__(
        self,
        client: Union[Anthropic, AsyncAnthropic],
        token_tracker: TokenTracker,
        google_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None,
        latex_template_path: Optional[str] = None,
        latex_generator: Optional[Any] = None,
        pdf_converter: Optional[Any] = None,
        scraper: Optional[Any] = None,
        notion_mcp: Optional[Any] = None,
        notion_database_id: Optional[str] = None,
        output_dir: str = "data/generated",
        pdf_content: Optional[Dict[str, Any]] = None,
        **kwargs  # Accept but ignore unused params for backward compatibility
    ):
        """
        Initialize the Orchestrator.

        Args:
            client: Anthropic API client
            token_tracker: Token usage tracker
            google_api_key: Google API key for Gemini models
            groq_api_key: Groq API key for fast inference
            latex_template_path: Path to LaTeX template
            latex_generator: LaTeX template processing service
            pdf_converter: PDF conversion service (compiles LaTeX to PDF)
            scraper: URL scraper service (rtrvr.ai)
            notion_mcp: Notion MCP client for tracking
            notion_database_id: Notion database ID for tracking
            output_dir: Directory for generated files
            pdf_content: Parsed master PDF content
        """
        super().__init__(client, token_tracker, google_api_key, groq_api_key)

        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Store PDF content for profile analysis
        self.pdf_content = pdf_content

        # Initialize only the 3 essential agents - pass groq_api_key for fast inference
        self.jd_fetcher = JDFetcherAgent(client, token_tracker, scraper, google_api_key, groq_api_key)
        self.profile_analyzer = ProfileAnalyzerAgent(client, token_tracker, None, google_api_key, groq_api_key)
        # Use pdf_converter for actual PDF generation (has compile_to_pdf method)
        self.resume_generator = ResumeGeneratorAgent(
            client, token_tracker, latex_template_path, pdf_converter, google_api_key, groq_api_key
        )

        # Initialize Notion tracker if configured
        self.notion_tracker = None
        if notion_mcp and notion_database_id:
            self.notion_tracker = NotionTrackerAgent(
                client, token_tracker, notion_mcp, notion_database_id, google_api_key, groq_api_key
            )
            logger.info("Notion tracker enabled")

        # Tracking file
        self.tracking_file = Path("data/tracking.json")

        logger.info(f"OrchestratorAgent initialized (simplified pipeline with Groq)")

    def set_pdf_content(self, pdf_content: Dict[str, Any]):
        """Set the PDF content for profile analysis."""
        self.pdf_content = pdf_content
        logger.info("PDF content set for profile analysis")

    def get_system_prompt(self) -> str:
        """Return the system prompt for orchestration."""
        return """You are a workflow coordinator for ATS resume generation."""

    async def execute(self, *args, **kwargs):
        """Not used - see process_job for the main execution."""
        raise NotImplementedError("Use process_job() instead")

    async def process_job(
        self,
        job_input: JobInput,
        github_username: str = None  # Deprecated, not used
    ) -> AsyncGenerator[ProcessingProgress, None]:
        """
        Process a single job application with PDF-based profile.

        Args:
            job_input: Job input data (URL or description)
            github_username: Deprecated - not used

        Yields:
            ProcessingProgress updates for each step
        """
        logger.info(f"Processing job: {job_input.company_name or 'Unknown'} - {job_input.role or 'Unknown'}")

        # Check PDF content is available
        if not self.pdf_content:
            yield ProcessingProgress(
                step=AgentStep.ERROR,
                status="error",
                message="No master PDF uploaded. Please upload your resume/portfolio PDF first."
            )
            return

        # Set job info for token tracking
        self.token_tracker.set_job_info(
            job_id=f"{job_input.company_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            company=job_input.company_name,
            role=job_input.role
        )

        jd: Optional[JobDescription] = None
        profile: Optional[CandidateProfile] = None
        resume_path: Optional[str] = None
        cover_letter_path: Optional[str] = None
        notion_url: Optional[str] = None

        try:
            # ============== Step 1: Fetch JD ==============
            yield ProcessingProgress(
                step=AgentStep.FETCHING_JD,
                status="in_progress",
                model=ModelTier.HAIKU,
                message="Scraping and parsing job description with rtrvr.ai..."
            )

            jd = await self.jd_fetcher.execute(job_input=job_input)

            # Use input overrides if provided
            if job_input.company_name:
                jd.company = job_input.company_name
            if job_input.role:
                jd.job_title = job_input.role

            yield ProcessingProgress(
                step=AgentStep.FETCHING_JD,
                status="completed",
                model=ModelTier.HAIKU,
                data={"job_title": jd.job_title, "company": jd.company}
            )

            # ============== Step 2: Analyze Profile from PDF ==============
            yield ProcessingProgress(
                step=AgentStep.ANALYZING_PROFILE,
                status="in_progress",
                model=ModelTier.SONNET,
                message="Analyzing your profile and selecting top 3 matching projects..."
            )

            # Pass PDF content to profile analyzer
            profile = await self.profile_analyzer.execute(
                job_description=jd,
                pdf_content=self.pdf_content
            )

            yield ProcessingProgress(
                step=AgentStep.ANALYZING_PROFILE,
                status="completed",
                model=ModelTier.SONNET,
                data={
                    "skills_matched": len(profile.jd_skill_matches),
                    "projects_selected": len(profile.top_projects)
                }
            )

            # ============== Step 3: Generate Resume ==============
            yield ProcessingProgress(
                step=AgentStep.GENERATING_RESUME,
                status="in_progress",
                model=ModelTier.SONNET,
                message="Generating 1-page ATS-optimized resume with Claude Sonnet..."
            )

            resume = await self.resume_generator.execute(jd, profile)

            # Use PDF path from resume generator (compile_to_pdf saves both .tex and .pdf)
            resume_path = resume.pdf_path or resume.tex_path

            # Fallback: save .tex manually if PDF compilation failed
            if not resume_path:
                resume_path = await self._save_generated_file(
                    content=resume.latex_content,
                    company=jd.company,
                    role=jd.job_title,
                    file_type="resume",
                    extension=".tex"
                )
                logger.warning("PDF compilation failed, saved .tex file only")

            yield ProcessingProgress(
                step=AgentStep.GENERATING_RESUME,
                status="completed",
                model=ModelTier.SONNET,
                data={
                    "path": resume_path,
                    "pdf_path": resume.pdf_path,
                    "tex_path": resume.tex_path,
                    "keywords_matched": len(resume.keywords_included),
                    "ats_score": resume.ats_score
                }
            )

            # Save to local tracking (silent, no progress update needed)
            await self._save_to_tracking(jd, resume_path, None, None)

            # ============== Step 4: Update Notion (if configured) ==============
            notion_url = None
            if self.notion_tracker:
                yield ProcessingProgress(
                    step=AgentStep.UPDATING_NOTION,
                    status="in_progress",
                    model=ModelTier.HAIKU,
                    message="Updating Notion with application details..."
                )

                try:
                    notion_entry = await self.notion_tracker.execute(
                        job_description=jd,
                        resume_path=resume_path,
                        source_url=job_input.job_url
                    )
                    notion_url = notion_entry.page_url

                    yield ProcessingProgress(
                        step=AgentStep.UPDATING_NOTION,
                        status="completed",
                        model=ModelTier.HAIKU,
                        data={
                            "page_id": notion_entry.page_id,
                            "page_url": notion_url
                        }
                    )
                    logger.info(f"Notion entry created: {notion_url}")
                except Exception as e:
                    logger.error(f"Failed to update Notion: {e}")
                    yield ProcessingProgress(
                        step=AgentStep.UPDATING_NOTION,
                        status="completed",
                        model=ModelTier.HAIKU,
                        message=f"Notion update failed: {str(e)}"
                    )

            # ============== Final: Complete ==============
            yield ProcessingProgress(
                step=AgentStep.COMPLETED,
                status="completed",
                data={
                    "company": jd.company,
                    "role": jd.job_title,
                    "resume_path": resume_path,
                    "notion_url": notion_url,
                    "costs": self.token_tracker.get_summary()
                }
            )

            # Save token usage
            self.token_tracker.save()

        except Exception as e:
            logger.error(f"Pipeline failed: {e}")
            yield ProcessingProgress(
                step=AgentStep.ERROR,
                status="error",
                message=str(e),
                data={
                    "error_type": type(e).__name__,
                    "costs_so_far": self.token_tracker.get_summary()
                }
            )
            raise

    async def _save_generated_file(
        self,
        content: str,
        company: str,
        role: str,
        file_type: str,
        extension: str
    ) -> str:
        """Save a generated file and return its path."""
        # Clean filename
        safe_company = "".join(c if c.isalnum() else "_" for c in company)
        safe_role = "".join(c if c.isalnum() else "_" for c in role)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        filename = f"{safe_company}_{safe_role}_{file_type}_{timestamp}{extension}"
        filepath = self.output_dir / filename

        filepath.write_text(content)
        logger.info(f"Saved {file_type} to {filepath}")

        return str(filepath)

    async def _save_to_tracking(
        self,
        jd: JobDescription,
        resume_path: str,
        cover_letter_path: str,
        notion_url: Optional[str]
    ):
        """Save application to local tracking file."""
        import uuid

        entry = {
            "id": str(uuid.uuid4()),
            "company": jd.company,
            "role": jd.job_title,
            "generated_at": datetime.now().isoformat(),
            "resume_path": resume_path,
            "cover_letter_path": cover_letter_path,
            "notion_url": notion_url,
            "status": "completed",
            "token_usage": self.token_tracker.get_summary()
        }

        # Load existing tracking data
        existing = {"generated": []}
        if self.tracking_file.exists():
            try:
                existing = json.loads(self.tracking_file.read_text())
            except (json.JSONDecodeError, IOError):
                existing = {"generated": []}

        # Append new entry
        existing["generated"].append(entry)

        # Save
        self.tracking_file.parent.mkdir(parents=True, exist_ok=True)
        self.tracking_file.write_text(json.dumps(existing, indent=2))

    def get_pipeline_info(self) -> Dict[str, Any]:
        """Get information about the pipeline configuration."""
        return {
            "flow": "Simplified PDF-based (3 steps)",
            "agents": [
                {"name": "jd_fetcher", "model": self.jd_fetcher.model, "task": "Scrape JD with rtrvr.ai"},
                {"name": "profile_analyzer", "model": self.profile_analyzer.model, "task": "Analyze PDF, select top 3 projects"},
                {"name": "resume_generator", "model": self.resume_generator.model, "task": "Generate 1-page ATS resume"},
            ],
            "pdf_loaded": self.pdf_content is not None
        }
