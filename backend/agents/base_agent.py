"""
Base Agent Class with Automatic Model Selection

All agents inherit from this base class which provides:
- Automatic model selection based on agent type (Claude, Gemini, or Groq)
- Token tracking for all API calls
- Common utility methods
- Error handling

Model Assignment:
- Claude Sonnet: Resume Generator (ATS optimization, LaTeX generation)
- Groq Llama 70B: Everything else (JD Fetcher, Profile Analyzer, etc.) - Fast & Free!
"""

import json
import re
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union

from anthropic import Anthropic, AsyncAnthropic
import google.generativeai as genai
from groq import Groq, AsyncGroq

from backend.config.models import (
    get_model_for_agent,
    get_model_config,
    get_provider_for_agent,
    ModelProvider,
    is_claude_model
)
from backend.config.prompts import get_prompt_for_agent
from backend.services.token_tracker import TokenTracker

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Base class for all agents with automatic model selection.

    Model Selection (CRITICAL for cost optimization):
    - Claude Sonnet: resume_generator (quality is critical)
    - Gemini 2.5 Pro: profile_analyzer (deep code understanding)
    - Gemini 2.5 Flash: jd_fetcher, cover_letter, notion_tracker, orchestrator

    All subclasses automatically get the correct model based on their class name.
    """

    def __init__(
        self,
        client: Union[Anthropic, AsyncAnthropic],
        token_tracker: TokenTracker,
        google_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None,
        custom_model: Optional[str] = None
    ):
        """
        Initialize the agent.

        Args:
            client: Anthropic API client (sync or async)
            token_tracker: TokenTracker instance for logging usage
            google_api_key: Optional Google API key for Gemini models
            groq_api_key: Optional Groq API key for Llama/Mixtral models
            custom_model: Optional override for the model selection
        """
        self.anthropic_client = client
        self.token_tracker = token_tracker
        self.google_api_key = google_api_key
        self.groq_api_key = groq_api_key

        # Configure Gemini if API key provided
        if google_api_key:
            genai.configure(api_key=google_api_key)

        # Initialize Groq client if API key provided
        self.groq_client = AsyncGroq(api_key=groq_api_key) if groq_api_key else None

        # Derive agent name from class name (e.g., "ProfileAnalyzerAgent" -> "profile_analyzer")
        self.agent_name = self._derive_agent_name()

        # Get model config based on agent name
        self.model_config = get_model_config(self.agent_name)
        self.model = custom_model or self.model_config.model_id
        self.provider = self.model_config.provider

        # Flag indicating if this agent uses Claude
        self.uses_claude = is_claude_model(self.agent_name)

        logger.info(
            f"Initialized {self.__class__.__name__} with model: {self.model} "
            f"({self.model_config.display_name} - {self.provider.value})"
        )

    def _derive_agent_name(self) -> str:
        """
        Derive agent name from class name.

        Examples:
            ProfileAnalyzerAgent -> profile_analyzer
            JDFetcherAgent -> jd_fetcher
            CoverLetterAgent -> cover_letter
        """
        class_name = self.__class__.__name__

        # Remove 'Agent' suffix
        name = class_name.replace("Agent", "")

        # Convert CamelCase to snake_case
        name = re.sub(r'(?<!^)(?=[A-Z])', '_', name).lower()

        return name

    async def call_llm(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs
    ) -> str:
        """
        Make an LLM call with automatic model selection and token tracking.

        Automatically routes to Claude, Gemini, or Groq based on agent configuration.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            system_prompt: Optional system prompt (defaults to agent's prompt)
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            **kwargs: Additional arguments passed to the API

        Returns:
            The generated text content
        """
        system = system_prompt or self.get_system_prompt()

        logger.debug(f"{self.agent_name} calling {self.provider.value} with model: {self.model}")

        if self.provider == ModelProvider.ANTHROPIC:
            return await self._call_anthropic(messages, system, max_tokens, temperature, **kwargs)
        elif self.provider == ModelProvider.GROQ:
            return await self._call_groq(messages, system, max_tokens, temperature)
        else:
            return await self._call_gemini(messages, system, max_tokens, temperature)

    async def _call_anthropic(
        self,
        messages: List[Dict[str, str]],
        system: str,
        max_tokens: int,
        temperature: float,
        **kwargs
    ) -> str:
        """Call Anthropic Claude API."""
        # Handle both sync and async clients
        if isinstance(self.anthropic_client, AsyncAnthropic):
            response = await self.anthropic_client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=messages,
                temperature=temperature,
                **kwargs
            )
        else:
            response = self.anthropic_client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=messages,
                temperature=temperature,
                **kwargs
            )

        # Track token usage
        usage_info = self.token_tracker.log(
            agent=self.agent_name,
            model=self.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens
        )

        logger.info(
            f"{self.agent_name} Claude API call: "
            f"input={response.usage.input_tokens}, "
            f"output={response.usage.output_tokens}, "
            f"cost=${usage_info['cost']:.4f}"
        )

        # Extract text from response
        if response.content and len(response.content) > 0:
            return response.content[0].text
        return ""

    async def _call_gemini(
        self,
        messages: List[Dict[str, str]],
        system: str,
        max_tokens: int,
        temperature: float
    ) -> str:
        """Call Google Gemini API."""
        # Create Gemini model with system instruction
        # Note: Don't use response_mime_type="application/json" as it causes truncation
        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction=system,
            generation_config=genai.GenerationConfig(
                max_output_tokens=max_tokens,
                temperature=temperature
            )
        )

        # Convert messages to Gemini format
        gemini_messages = []
        for msg in messages:
            role = "user" if msg["role"] == "user" else "model"
            gemini_messages.append({
                "role": role,
                "parts": [msg["content"]]
            })

        # Make the API call
        response = model.generate_content(gemini_messages)

        # Estimate token usage (Gemini doesn't always provide exact counts)
        input_text = system + " ".join([m["content"] for m in messages])
        input_tokens = len(input_text) // 4  # Rough estimate
        output_tokens = len(response.text) // 4 if response.text else 0

        # Track token usage
        usage_info = self.token_tracker.log(
            agent=self.agent_name,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens
        )

        logger.info(
            f"{self.agent_name} Gemini API call: "
            f"input~{input_tokens}, "
            f"output~{output_tokens}, "
            f"cost=${usage_info['cost']:.4f}"
        )

        return response.text if response.text else ""

    async def _call_groq(
        self,
        messages: List[Dict[str, str]],
        system: str,
        max_tokens: int,
        temperature: float
    ) -> str:
        """Call Groq API for fast inference with Llama/Mixtral models."""
        if not self.groq_client:
            raise ValueError("Groq API key not configured")

        # Build messages with system prompt
        groq_messages = [{"role": "system", "content": system}]
        for msg in messages:
            groq_messages.append({
                "role": msg["role"],
                "content": msg["content"]
            })

        # Make the API call
        response = await self.groq_client.chat.completions.create(
            model=self.model,
            messages=groq_messages,
            max_tokens=max_tokens,
            temperature=temperature
        )

        # Extract token usage
        input_tokens = response.usage.prompt_tokens if response.usage else 0
        output_tokens = response.usage.completion_tokens if response.usage else 0

        # Track token usage
        usage_info = self.token_tracker.log(
            agent=self.agent_name,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens
        )

        logger.info(
            f"{self.agent_name} Groq API call: "
            f"input={input_tokens}, "
            f"output={output_tokens}, "
            f"cost=${usage_info['cost']:.4f} (FREE)"
        )

        # Extract text from response
        if response.choices and len(response.choices) > 0:
            return response.choices[0].message.content or ""
        return ""

    def call_llm_sync(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs
    ) -> str:
        """
        Synchronous version of call_llm.

        For use when async is not available.
        """
        system = system_prompt or self.get_system_prompt()

        if self.provider == ModelProvider.ANTHROPIC:
            return self._call_anthropic_sync(messages, system, max_tokens, temperature, **kwargs)
        else:
            return self._call_gemini_sync(messages, system, max_tokens, temperature)

    def _call_anthropic_sync(
        self,
        messages: List[Dict[str, str]],
        system: str,
        max_tokens: int,
        temperature: float,
        **kwargs
    ) -> str:
        """Synchronous Claude API call."""
        if isinstance(self.anthropic_client, AsyncAnthropic):
            raise ValueError("Cannot use sync method with async client")

        response = self.anthropic_client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            temperature=temperature,
            **kwargs
        )

        # Track token usage
        self.token_tracker.log(
            agent=self.agent_name,
            model=self.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens
        )

        if response.content and len(response.content) > 0:
            return response.content[0].text
        return ""

    def _call_gemini_sync(
        self,
        messages: List[Dict[str, str]],
        system: str,
        max_tokens: int,
        temperature: float
    ) -> str:
        """Synchronous Gemini API call."""
        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction=system,
            generation_config=genai.GenerationConfig(
                max_output_tokens=max_tokens,
                temperature=temperature
            )
        )

        gemini_messages = []
        for msg in messages:
            role = "user" if msg["role"] == "user" else "model"
            gemini_messages.append({
                "role": role,
                "parts": [msg["content"]]
            })

        response = model.generate_content(gemini_messages)

        # Estimate and track token usage
        input_text = system + " ".join([m["content"] for m in messages])
        input_tokens = len(input_text) // 4
        output_tokens = len(response.text) // 4 if response.text else 0

        self.token_tracker.log(
            agent=self.agent_name,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens
        )

        return response.text if response.text else ""

    def get_system_prompt(self) -> str:
        """
        Return the system prompt for this agent.

        Override this method in subclasses for custom prompts.
        Default implementation uses prompts from config.
        """
        return get_prompt_for_agent(self.agent_name)

    @abstractmethod
    async def execute(self, *args, **kwargs) -> Any:
        """
        Execute the agent's main task.

        All subclasses must implement this method.
        """
        pass

    def _parse_json(self, text: str) -> Dict[str, Any]:
        """
        Parse JSON from LLM response, handling markdown code blocks and malformed JSON.

        Args:
            text: Raw text that may contain JSON

        Returns:
            Parsed dictionary
        """
        if not text:
            return {}

        # Try to extract JSON from markdown code blocks
        # Pattern handles ```json, ``` json, or just ```
        json_match = re.search(r'```(?:json)?\s*\n?([\s\S]*?)\n?```', text, re.IGNORECASE)
        if json_match:
            text = json_match.group(1)
        else:
            # Try to find JSON object directly (starts with { ends with })
            json_obj_match = re.search(r'(\{[\s\S]*\})', text)
            if json_obj_match:
                text = json_obj_match.group(1)

        # Clean up common issues
        text = text.strip()

        # Apply multiple JSON fixes for malformed responses
        text = self._fix_json(text)

        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.warning(f"Initial JSON parse failed: {e}")

            # Try progressive fixing strategies
            fixed_text = self._aggressive_json_fix(text)
            try:
                return json.loads(fixed_text)
            except json.JSONDecodeError:
                pass

            # Last resort: try to find and parse the first valid JSON object
            try:
                start = text.find('{')
                end = text.rfind('}')
                if start != -1 and end != -1 and end > start:
                    potential_json = text[start:end+1]
                    potential_json = self._fix_json(potential_json)
                    return json.loads(potential_json)
            except:
                pass

            logger.error(f"All JSON parse attempts failed. Text preview: {text[:500]}")
            return {}

    def _fix_json(self, text: str) -> str:
        """Apply common JSON fixes."""
        # Remove trailing commas before closing brackets
        text = re.sub(r',(\s*[}\]])', r'\1', text)

        # Fix unescaped newlines in strings
        text = re.sub(r'(?<!\\)\n(?=[^"]*"[^"]*$)', r'\\n', text)

        # Remove control characters except newlines/tabs
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)

        return text

    def _aggressive_json_fix(self, text: str) -> str:
        """More aggressive JSON repair for malformed responses."""
        # Apply basic fixes first
        text = self._fix_json(text)

        # Fix missing commas between array elements or object properties
        # Pattern: }" or ]" followed by " or { or [
        text = re.sub(r'(\}|\])\s*("|\{|\[)', r'\1,\2', text)

        # Fix missing commas after string values
        text = re.sub(r'"\s+(")', r'",\1', text)

        # Fix missing commas after numbers followed by strings
        text = re.sub(r'(\d)\s+(")', r'\1,\2', text)

        # Fix missing commas after true/false/null followed by strings
        text = re.sub(r'(true|false|null)\s+(")', r'\1,\2', text)

        # Remove any text after the last }
        last_brace = text.rfind('}')
        if last_brace != -1:
            text = text[:last_brace+1]

        return text

    def _truncate_text(self, text: str, max_length: int) -> str:
        """Truncate text to a maximum length, preserving word boundaries."""
        if len(text) <= max_length:
            return text

        truncated = text[:max_length]
        # Try to break at a word boundary
        last_space = truncated.rfind(' ')
        if last_space > max_length * 0.8:
            truncated = truncated[:last_space]

        return truncated + "..."

    def _escape_latex(self, text: str) -> str:
        """Escape special LaTeX characters."""
        special_chars = {
            '%': r'\%',
            '&': r'\&',
            '$': r'\$',
            '#': r'\#',
            '_': r'\_',
            '{': r'\{',
            '}': r'\}',
            '~': r'\textasciitilde{}',
            '^': r'\textasciicircum{}',
        }
        for char, escaped in special_chars.items():
            text = text.replace(char, escaped)
        return text

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the model used by this agent."""
        return {
            "agent": self.agent_name,
            "model": self.model,
            "provider": self.provider.value,
            "display_name": self.model_config.display_name,
            "uses_claude": self.uses_claude
        }


class AgentError(Exception):
    """Base exception for agent errors."""

    def __init__(self, agent_name: str, message: str, details: Optional[Dict] = None):
        self.agent_name = agent_name
        self.message = message
        self.details = details or {}
        super().__init__(f"[{agent_name}] {message}")


class AgentParseError(AgentError):
    """Error parsing LLM output."""
    pass


class AgentExecutionError(AgentError):
    """Error during agent execution."""
    pass
