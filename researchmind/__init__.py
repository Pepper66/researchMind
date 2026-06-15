"""researchMind public API.

The original internal package name is kept as a compatibility layer while the
project moves to the researchMind identity.
"""

from corecoder import Agent, ALL_TOOLS, Config, LLM, __version__

__all__ = ["Agent", "LLM", "Config", "ALL_TOOLS", "__version__"]
