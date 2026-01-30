"""
Pydantic Models and Schemas

Defines all data models used across the application for validation and serialization.
"""

from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, HttpUrl, field_validator


# ============== Enums ==============

class JobStatus(str, Enum):
    """Status of a job application."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentStep(str, Enum):
    """Workflow steps performed by agents."""
    FETCHING_JD = "fetching_jd"
    ANALYZING_PROFILE = "analyzing_profile"
    GENERATING_RESUME = "generating_resume"
    GENERATING_COVER_LETTER = "generating_cover_letter"
    UPDATING_NOTION = "updating_notion"
    SAVING_TRACKING = "saving_tracking"
    COMPLETED = "completed"
    ERROR = "error"


class ModelTier(str, Enum):
    """Model tier indicators."""
    HAIKU = "haiku"
    SONNET = "sonnet"


# ============== Job Description Models ==============

class JobInput(BaseModel):
    """Input for a single job application."""
    company_name: Optional[str] = None
    role: Optional[str] = None
    job_url: Optional[str] = None
    job_description: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "company_name": "Google",
                "role": "Software Engineer",
                "job_url": "https://careers.google.com/jobs/123",
                "job_description": None
            }
        }


class JobDescription(BaseModel):
    """Parsed job description."""
    job_title: str
    company: str
    location: Optional[str] = None
    required_skills: Optional[List[str]] = Field(default_factory=list)
    preferred_skills: Optional[List[str]] = Field(default_factory=list)
    responsibilities: Optional[List[str]] = Field(default_factory=list)

    @field_validator('required_skills', 'preferred_skills', 'responsibilities', mode='before')
    @classmethod
    def none_to_empty_list(cls, v):
        return v if v is not None else []
    qualifications: Optional[str] = None
    salary_range: Optional[str] = None
    employment_type: Optional[str] = None
    raw_text: Optional[str] = None
    source_url: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "job_title": "Senior Software Engineer",
                "company": "Google",
                "location": "Mountain View, CA",
                "required_skills": ["Python", "Go", "Kubernetes"],
                "preferred_skills": ["GCP", "Terraform"],
                "responsibilities": [
                    "Design and implement distributed systems",
                    "Lead code reviews and mentor junior engineers"
                ],
                "qualifications": "BS in CS + 5 years experience",
                "salary_range": "$180,000 - $250,000",
                "employment_type": "Full-time"
            }
        }


# ============== GitHub Profile Models ==============

class GitHubRepo(BaseModel):
    """GitHub repository information."""
    name: str
    description: Optional[str] = None
    languages: Dict[str, int] = Field(default_factory=dict)
    stars: int = 0
    forks: int = 0
    url: str
    readme: Optional[str] = None
    topics: List[str] = Field(default_factory=list)


class TechnicalSkill(BaseModel):
    """A technical skill with proficiency."""
    name: str
    category: str  # language, framework, tool, database, cloud
    proficiency: Optional[str] = None  # expert, proficient, familiar
    projects_used: List[str] = Field(default_factory=list)


class ProjectHighlight(BaseModel):
    """A highlighted project from GitHub."""
    name: str
    description: str
    technologies: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    url: Optional[str] = None
    relevance_score: Optional[float] = None  # 0-1 score for JD relevance


class CandidateProfile(BaseModel):
    """Analyzed candidate profile from GitHub."""
    github_username: str
    name: Optional[str] = None
    bio: Optional[str] = None
    email: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None

    # Skills
    technical_skills: List[TechnicalSkill] = Field(default_factory=list)
    primary_languages: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)

    # Projects
    top_projects: List[ProjectHighlight] = Field(default_factory=list)
    total_repos: int = 0
    total_stars: int = 0

    # Expertise
    areas_of_expertise: List[str] = Field(default_factory=list)
    specializations: List[str] = Field(default_factory=list)

    # For JD matching
    jd_skill_matches: List[str] = Field(default_factory=list)
    jd_relevance_summary: Optional[str] = None


# ============== Resume/Cover Letter Models ==============

class GeneratedResume(BaseModel):
    """Generated resume output."""
    latex_content: str
    pdf_path: Optional[str] = None
    tex_path: Optional[str] = None
    keywords_included: List[str] = Field(default_factory=list)
    ats_score: Optional[float] = None  # Estimated ATS compatibility score


class GeneratedCoverLetter(BaseModel):
    """Generated cover letter output."""
    latex_content: str
    pdf_path: Optional[str] = None
    tex_path: Optional[str] = None
    key_points: List[str] = Field(default_factory=list)


# ============== Tracking Models ==============

class TokenUsageBreakdown(BaseModel):
    """Token usage for a single agent."""
    model: str
    model_tier: ModelTier
    calls: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost: float


class TokenUsageSummary(BaseModel):
    """Summary of token usage for a job."""
    total_tokens: int
    total_input_tokens: int
    total_output_tokens: int
    total_cost: str
    total_cost_raw: float
    breakdown: Dict[str, TokenUsageBreakdown]


class ApplicationRecord(BaseModel):
    """Record of a processed job application."""
    id: str
    company: str
    role: str
    generated_at: datetime
    resume_path: Optional[str] = None
    cover_letter_path: Optional[str] = None
    notion_url: Optional[str] = None
    status: JobStatus
    token_usage: Optional[TokenUsageSummary] = None
    job_description: Optional[JobDescription] = None
    error_message: Optional[str] = None


# ============== API Request/Response Models ==============

class ExcelUploadResponse(BaseModel):
    """Response after uploading an Excel file."""
    job_id: str
    job_count: int
    jobs: List[JobInput]


class URLSubmitRequest(BaseModel):
    """Request to submit a single job URL."""
    url: str
    company: Optional[str] = None
    role: Optional[str] = None


class URLSubmitResponse(BaseModel):
    """Response after submitting a URL."""
    job_id: str


class ProcessingProgress(BaseModel):
    """Progress update during processing."""
    step: AgentStep
    status: str  # pending, in_progress, completed, error
    model: Optional[ModelTier] = None
    message: Optional[str] = None
    data: Optional[Dict[str, Any]] = None


class JobResult(BaseModel):
    """Final result of job processing."""
    job_id: str
    company: str
    role: str
    status: JobStatus
    resume_path: Optional[str] = None
    cover_letter_path: Optional[str] = None
    notion_url: Optional[str] = None
    costs: Optional[TokenUsageSummary] = None
    error: Optional[str] = None


class CostEstimate(BaseModel):
    """Estimated cost for processing."""
    agent: str
    model: str
    input_tokens: int
    output_tokens: int
    estimated_cost: str


class CostEstimateSummary(BaseModel):
    """Summary of estimated costs."""
    breakdown: Dict[str, CostEstimate]
    total_input_tokens: int
    total_output_tokens: int
    total_estimated_cost: str
    cost_range: str


# ============== Notion Models ==============

class NotionPageProperties(BaseModel):
    """Properties for a Notion database entry."""
    company: str
    role: str
    status: str = "Applied"
    date_applied: str
    job_url: Optional[str] = None
    resume_link: Optional[str] = None
    cover_letter_link: Optional[str] = None
    jd_summary: Optional[str] = None
    notes: Optional[str] = None


class NotionEntry(BaseModel):
    """Notion page entry result."""
    page_id: str
    page_url: str
    properties: NotionPageProperties


# ============== WebSocket Message Models ==============

class WSMessage(BaseModel):
    """WebSocket message structure."""
    type: str  # progress, cost_update, error, complete
    data: Dict[str, Any]


class WSProgressMessage(WSMessage):
    """Progress update via WebSocket."""
    type: str = "progress"
    data: ProcessingProgress


class WSCostMessage(WSMessage):
    """Cost update via WebSocket."""
    type: str = "cost_update"
    data: TokenUsageSummary


class WSErrorMessage(WSMessage):
    """Error message via WebSocket."""
    type: str = "error"
    data: Dict[str, str]  # Contains "message" key


class WSCompleteMessage(WSMessage):
    """Completion message via WebSocket."""
    type: str = "complete"
    data: JobResult
