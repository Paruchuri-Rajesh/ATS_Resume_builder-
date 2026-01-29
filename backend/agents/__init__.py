"""
AI Agents for Resume Generation System

Model Selection Summary:
========================
EXPENSIVE (Sonnet): profile_analyzer, resume_generator
CHEAP (Haiku): jd_fetcher, cover_letter, notion_tracker, orchestrator

This ensures optimal cost while maintaining quality where it matters most.
"""

from backend.agents.base_agent import BaseAgent, AgentError, AgentParseError, AgentExecutionError
from backend.agents.jd_fetcher import JDFetcherAgent
from backend.agents.profile_analyzer import ProfileAnalyzerAgent
from backend.agents.resume_generator import ResumeGeneratorAgent
from backend.agents.cover_letter_agent import CoverLetterAgent
from backend.agents.notion_tracker import NotionTrackerAgent
from backend.agents.orchestrator import OrchestratorAgent

__all__ = [
    # Base
    "BaseAgent",
    "AgentError",
    "AgentParseError",
    "AgentExecutionError",
    # Agents (in pipeline order)
    "JDFetcherAgent",        # HAIKU
    "ProfileAnalyzerAgent",  # SONNET
    "ResumeGeneratorAgent",  # SONNET
    "CoverLetterAgent",      # HAIKU
    "NotionTrackerAgent",    # HAIKU
    "OrchestratorAgent",     # HAIKU
]
