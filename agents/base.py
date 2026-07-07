"""
Base Agent class defining Google ADK (Agent Development Kit) patterns.
Provides base attributes and structure for multi-agent coordination.
"""

from typing import Any, Dict

class BaseAgent:
    """
    Conceptual base class for all CursiveDecoder agents.
    Mirrors Google ADK structures: has a name, instruction, and an execution loop.
    """
    def __init__(self, name: str, instruction: str):
        self.name = name
        self.instruction = instruction

    def run(self, *args, **kwargs) -> Any:
        """Executes the agent's primary task."""
        raise NotImplementedError("Each agent must implement its run method.")
