"""
CONSULTAI Agent Orchestration Package
=====================================
Purpose: LangGraph workflows, agent interfaces, and execution engine.
Why it exists: Isolates AI pipeline from HTTP and persistence adapters.
Dependencies: langgraph, langchain-core, agent schemas.
Future extension: LLM providers; RAG tools; human-in-the-loop nodes.
"""

from app.agents.engine.execution_engine import ConsultationExecutionEngine

__all__ = ["ConsultationExecutionEngine"]
