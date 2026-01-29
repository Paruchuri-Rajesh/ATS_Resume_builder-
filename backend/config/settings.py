"""
Application Settings Configuration

Loads environment variables and provides configuration for the entire application.
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings

# Get the project root directory (parent of backend/)
PROJECT_ROOT = Path(__file__).parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Keys
    ANTHROPIC_API_KEY: str
    GOOGLE_API_KEY: Optional[str] = None  # For Gemini models (optional)
    GROQ_API_KEY: str  # For Groq models (fast & free)
    RTRVR_API_KEY: str  # For rtrvr.ai web scraping

    # GitHub Configuration
    GITHUB_TOKEN: str
    GITHUB_USERNAME: str

    # Notion Configuration
    NOTION_API_KEY: str
    NOTION_DATABASE_ID: str

    # Application Settings
    APP_NAME: str = "AI Resume Generator"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Server Settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Frontend URL for CORS
    FRONTEND_URL: str = "http://localhost:3000"

    # File Paths
    DATA_DIR: str = "data"
    GENERATED_DIR: str = "data/generated"
    UPLOADS_DIR: str = "data/uploads"
    TEMPLATES_DIR: str = "backend/templates"
    TOKEN_USAGE_FILE: str = "data/token_usage.json"
    TRACKING_FILE: str = "data/tracking.json"

    # LaTeX Template
    LATEX_TEMPLATE_PATH: str = "backend/templates/resume_template.tex"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///data/resume_agent.db"

    # Rate Limiting
    GITHUB_RATE_LIMIT_DELAY: float = 0.5  # seconds between GitHub API calls
    NOTION_RATE_LIMIT_DELAY: float = 0.3  # seconds between Notion API calls

    # Token Limits
    MAX_README_LENGTH: int = 3000  # Truncate README to this length
    MAX_JD_LENGTH: int = 8000     # Truncate job description to this length
    MAX_REPOS_TO_ANALYZE: int = 10  # Maximum repos to analyze per profile

    # Cache Settings
    PROFILE_CACHE_ENABLED: bool = True  # Cache GitHub profile analysis

    class Config:
        env_file = str(PROJECT_ROOT / ".env")
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Convenience function for accessing settings
settings = get_settings()
