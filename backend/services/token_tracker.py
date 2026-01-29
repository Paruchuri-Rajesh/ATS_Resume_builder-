"""
Token Usage Tracking Service

Tracks token usage and costs for all API calls in the system.
Provides real-time cost monitoring and historical analysis.
"""

import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
import threading


# Pricing per 1M tokens (as of January 2025)
PRICING = {
    "claude-sonnet-4-5-20250514": {"input": 3.00, "output": 15.00},
    "claude-haiku-4-5-20250514": {"input": 0.25, "output": 1.25},
}


@dataclass
class AgentUsage:
    """Token usage for a single agent."""
    model: str
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SessionUsage:
    """Token usage for an entire session."""
    session_id: str
    started_at: str
    job_id: Optional[str] = None
    company: Optional[str] = None
    role: Optional[str] = None
    agents: Dict[str, AgentUsage] = field(default_factory=dict)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost: float = 0.0
    completed_at: Optional[str] = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data['agents'] = {k: v.to_dict() if isinstance(v, AgentUsage) else v
                         for k, v in self.agents.items()}
        return data


class TokenTracker:
    """
    Tracks token usage and costs across all agent calls.

    Features:
    - Real-time cost tracking per agent
    - Session-based logging
    - Persistent storage to JSON file
    - Cost breakdown by model tier
    - Historical analysis capabilities
    """

    def __init__(self, log_file: str = "data/token_usage.json"):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

        self.current_session = SessionUsage(
            session_id=datetime.now().strftime("%Y%m%d_%H%M%S_%f"),
            started_at=datetime.now().isoformat()
        )

    def set_job_info(self, job_id: str, company: str = None, role: str = None):
        """Set job information for the current session."""
        self.current_session.job_id = job_id
        self.current_session.company = company
        self.current_session.role = role

    def log(
        self,
        agent: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Log token usage for an agent call.

        Args:
            agent: Name of the agent making the call
            model: Model identifier used
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            metadata: Optional additional metadata

        Returns:
            Dictionary with the logged usage details
        """
        pricing = PRICING.get(model, PRICING["claude-haiku-4-5-20250514"])
        cost = (input_tokens * pricing["input"] / 1_000_000) + \
               (output_tokens * pricing["output"] / 1_000_000)

        with self._lock:
            # Initialize agent if not exists
            if agent not in self.current_session.agents:
                self.current_session.agents[agent] = AgentUsage(model=model)

            agent_usage = self.current_session.agents[agent]
            agent_usage.calls += 1
            agent_usage.input_tokens += input_tokens
            agent_usage.output_tokens += output_tokens
            agent_usage.cost += cost

            # Update session totals
            self.current_session.total_input_tokens += input_tokens
            self.current_session.total_output_tokens += output_tokens
            self.current_session.total_cost += cost

        return {
            "agent": agent,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost": cost,
            "session_total_cost": self.current_session.total_cost
        }

    def get_summary(self) -> Dict[str, Any]:
        """
        Get current session summary.

        Returns:
            Dictionary with total tokens, cost, and breakdown by agent
        """
        with self._lock:
            breakdown = {}
            for agent_name, agent_usage in self.current_session.agents.items():
                if isinstance(agent_usage, AgentUsage):
                    breakdown[agent_name] = {
                        "model": agent_usage.model,
                        "model_tier": "sonnet" if "sonnet" in agent_usage.model else "haiku",
                        "calls": agent_usage.calls,
                        "input_tokens": agent_usage.input_tokens,
                        "output_tokens": agent_usage.output_tokens,
                        "total_tokens": agent_usage.input_tokens + agent_usage.output_tokens,
                        "cost": round(agent_usage.cost, 6)
                    }

            return {
                "session_id": self.current_session.session_id,
                "job_id": self.current_session.job_id,
                "company": self.current_session.company,
                "role": self.current_session.role,
                "total_tokens": (
                    self.current_session.total_input_tokens +
                    self.current_session.total_output_tokens
                ),
                "total_input_tokens": self.current_session.total_input_tokens,
                "total_output_tokens": self.current_session.total_output_tokens,
                "total_cost": f"${self.current_session.total_cost:.4f}",
                "total_cost_raw": round(self.current_session.total_cost, 6),
                "breakdown": breakdown
            }

    def get_agent_cost(self, agent: str) -> float:
        """Get the cost for a specific agent in the current session."""
        with self._lock:
            if agent in self.current_session.agents:
                return self.current_session.agents[agent].cost
            return 0.0

    def save(self) -> str:
        """
        Save current session to log file.

        Returns:
            Path to the log file
        """
        self.current_session.completed_at = datetime.now().isoformat()

        with self._lock:
            existing = []
            if self.log_file.exists():
                try:
                    existing = json.loads(self.log_file.read_text())
                except (json.JSONDecodeError, IOError):
                    existing = []

            existing.append(self.current_session.to_dict())
            self.log_file.write_text(json.dumps(existing, indent=2))

        return str(self.log_file)

    def reset_session(self):
        """Reset the current session (start fresh tracking)."""
        self.current_session = SessionUsage(
            session_id=datetime.now().strftime("%Y%m%d_%H%M%S_%f"),
            started_at=datetime.now().isoformat()
        )

    @classmethod
    def load_history(cls, log_file: str = "data/token_usage.json") -> List[Dict]:
        """
        Load historical token usage data.

        Args:
            log_file: Path to the log file

        Returns:
            List of session usage dictionaries
        """
        path = Path(log_file)
        if not path.exists():
            return []

        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, IOError):
            return []

    @classmethod
    def get_aggregate_stats(cls, log_file: str = "data/token_usage.json") -> Dict[str, Any]:
        """
        Get aggregate statistics across all sessions.

        Returns:
            Dictionary with aggregate stats
        """
        history = cls.load_history(log_file)

        if not history:
            return {
                "total_sessions": 0,
                "total_cost": "$0.00",
                "total_tokens": 0
            }

        total_cost = sum(s.get("total_cost", 0) for s in history
                        if isinstance(s.get("total_cost"), (int, float)))
        total_input = sum(s.get("total_input_tokens", 0) for s in history)
        total_output = sum(s.get("total_output_tokens", 0) for s in history)

        # Agent breakdown
        agent_totals = {}
        for session in history:
            for agent, usage in session.get("agents", {}).items():
                if agent not in agent_totals:
                    agent_totals[agent] = {
                        "calls": 0,
                        "tokens": 0,
                        "cost": 0.0
                    }
                agent_totals[agent]["calls"] += usage.get("calls", 0)
                agent_totals[agent]["tokens"] += (
                    usage.get("input_tokens", 0) +
                    usage.get("output_tokens", 0)
                )
                agent_totals[agent]["cost"] += usage.get("cost", 0)

        return {
            "total_sessions": len(history),
            "total_cost": f"${total_cost:.2f}",
            "total_cost_raw": total_cost,
            "total_tokens": total_input + total_output,
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "agent_breakdown": agent_totals,
            "average_cost_per_job": f"${total_cost / len(history):.2f}" if history else "$0.00"
        }


# Convenience function for creating a new tracker
def create_tracker(log_file: str = "data/token_usage.json") -> TokenTracker:
    """Create a new TokenTracker instance."""
    return TokenTracker(log_file)
