"""
Model Configuration for AI-Powered Resume Generation System

CRITICAL: Model Selection Strategy for Cost Optimization
=========================================================
- Claude Sonnet: Resume Generator ONLY (highest quality for final output)
- Gemini 2.5 Pro: Profile Analyzer (deep code understanding)
- Gemini 2.5 Flash: Everything else (JD Fetcher, Cover Letter, Notion Tracker, Orchestrator)
"""

from enum import Enum
from typing import Dict


class ModelProvider(Enum):
    """AI Model providers."""
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    GROQ = "groq"


class ModelConfig:
    """Configuration for a specific model."""
    def __init__(self, provider: ModelProvider, model_id: str, display_name: str):
        self.provider = provider
        self.model_id = model_id
        self.display_name = display_name


# Available models
MODELS = {
    # Claude models (Anthropic)
    "claude_sonnet": ModelConfig(
        ModelProvider.ANTHROPIC,
        "claude-sonnet-4-20250514",
        "Claude Sonnet 4"
    ),
    "claude_haiku": ModelConfig(
        ModelProvider.ANTHROPIC,
        "claude-3-5-haiku-latest",
        "Claude 3.5 Haiku"
    ),
    # Gemini models (Google) - optional fallback
    "gemini_pro": ModelConfig(
        ModelProvider.GOOGLE,
        "gemini-1.5-pro",
        "Gemini 1.5 Pro"
    ),
    "gemini_flash": ModelConfig(
        ModelProvider.GOOGLE,
        "gemini-2.0-flash-exp",
        "Gemini 2.0 Flash"
    ),
    # Groq models - Fast & Free
    "groq_llama70b": ModelConfig(
        ModelProvider.GROQ,
        "llama-3.3-70b-versatile",
        "Llama 3.3 70B (Groq)"
    ),
    "groq_llama8b": ModelConfig(
        ModelProvider.GROQ,
        "llama-3.1-8b-instant",
        "Llama 3.1 8B Instant (Groq)"
    ),
    "groq_mixtral": ModelConfig(
        ModelProvider.GROQ,
        "mixtral-8x7b-32768",
        "Mixtral 8x7B (Groq)"
    ),
}


# Agent to Model mapping - Using Groq (fast & free)
AGENT_MODEL_CONFIG: Dict[str, str] = {
    # Uses Groq Llama 70B - Simple coordination logic
    "orchestrator": "groq_llama70b",

    # Uses Groq Llama 70B - Extraction/parsing task
    "jd_fetcher": "groq_llama70b",
    "jdfetcher": "groq_llama70b",

    # Uses Groq Llama 70B - Profile analysis
    "profile_analyzer": "groq_llama70b",
    "profileanalyzer": "groq_llama70b",

    # Uses Groq Llama 70B - Fast & free resume generation
    "resume_generator": "groq_llama70b",
    "resumegenerator": "groq_llama70b",

    # Uses Groq Llama 70B - Template-based writing
    "cover_letter": "groq_llama70b",
    "coverletter": "groq_llama70b",

    # Uses Groq Llama 70B - Simple CRUD operations
    "notion_tracker": "groq_llama70b",
    "notiontracker": "groq_llama70b",
}


def get_model_config(agent_name: str) -> ModelConfig:
    """
    Get the model configuration for an agent.

    Args:
        agent_name: The name of the agent (case-insensitive)

    Returns:
        ModelConfig object with provider, model_id, and display_name
    """
    normalized_name = agent_name.lower().replace("_", "").replace("-", "")

    # Try exact match first
    model_key = AGENT_MODEL_CONFIG.get(agent_name.lower())
    if not model_key:
        model_key = AGENT_MODEL_CONFIG.get(normalized_name)
    if not model_key:
        model_key = "gemini_flash"  # Default to Gemini Flash

    return MODELS[model_key]


def get_model_for_agent(agent_name: str) -> str:
    """
    Get the model ID for an agent.

    Args:
        agent_name: The name of the agent (case-insensitive)

    Returns:
        The model identifier string
    """
    return get_model_config(agent_name).model_id


def get_provider_for_agent(agent_name: str) -> ModelProvider:
    """
    Get the provider for an agent.

    Args:
        agent_name: The name of the agent (case-insensitive)

    Returns:
        ModelProvider enum (ANTHROPIC or GOOGLE)
    """
    return get_model_config(agent_name).provider


def is_claude_model(agent_name: str) -> bool:
    """Check if an agent uses a Claude model."""
    return get_provider_for_agent(agent_name) == ModelProvider.ANTHROPIC


def is_gemini_model(agent_name: str) -> bool:
    """Check if an agent uses a Gemini model."""
    return get_provider_for_agent(agent_name) == ModelProvider.GOOGLE


# Pricing per 1M tokens (as of January 2025)
MODEL_PRICING = {
    "claude-sonnet-4-20250514": {
        "input": 3.00,
        "output": 15.00
    },
    "claude-3-5-haiku-latest": {
        "input": 0.25,
        "output": 1.25
    },
    "gemini-1.5-pro": {
        "input": 1.25,  # $1.25 per 1M input tokens
        "output": 5.00  # $5.00 per 1M output tokens
    },
    "gemini-2.0-flash-exp": {
        "input": 0.10,  # Experimental - free/low cost
        "output": 0.40
    },
    # Groq models - FREE
    "llama-3.3-70b-versatile": {
        "input": 0.00,  # Free on Groq
        "output": 0.00
    },
    "llama-3.1-8b-instant": {
        "input": 0.00,  # Free on Groq
        "output": 0.00
    },
    "mixtral-8x7b-32768": {
        "input": 0.00,  # Free on Groq
        "output": 0.00
    },
}


def calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """
    Calculate the cost for a given API call.

    Args:
        model: The model identifier
        input_tokens: Number of input tokens
        output_tokens: Number of output tokens

    Returns:
        Cost in dollars
    """
    # Default to Groq (free) pricing if model not found
    pricing = MODEL_PRICING.get(model, {"input": 0.00, "output": 0.00})

    input_cost = (input_tokens / 1_000_000) * pricing["input"]
    output_cost = (output_tokens / 1_000_000) * pricing["output"]

    return input_cost + output_cost


# Expected token usage per agent (for cost estimation)
EXPECTED_TOKENS = {
    "jd_fetcher": {"input": 3000, "output": 1500},
    "profile_analyzer": {"input": 15000, "output": 3000},
    "resume_generator": {"input": 8000, "output": 3500},
    "cover_letter": {"input": 5000, "output": 2000},
    "notion_tracker": {"input": 2000, "output": 500},
    "orchestrator": {"input": 3000, "output": 1000},
}


def estimate_job_cost() -> dict:
    """
    Estimate the total cost for processing one job application.

    Returns:
        Dictionary with cost breakdown and total
    """
    breakdown = {}
    total_cost = 0.0
    total_input = 0
    total_output = 0

    for agent, tokens in EXPECTED_TOKENS.items():
        config = get_model_config(agent)
        cost = calculate_cost(config.model_id, tokens["input"], tokens["output"])

        breakdown[agent] = {
            "model": config.display_name,
            "provider": config.provider.value,
            "input_tokens": tokens["input"],
            "output_tokens": tokens["output"],
            "estimated_cost": f"${cost:.4f}"
        }

        total_cost += cost
        total_input += tokens["input"]
        total_output += tokens["output"]

    return {
        "breakdown": breakdown,
        "total_input_tokens": total_input,
        "total_output_tokens": total_output,
        "total_estimated_cost": f"${total_cost:.2f}",
        "cost_range": f"${total_cost * 0.9:.2f} - ${total_cost * 1.2:.2f}"
    }
