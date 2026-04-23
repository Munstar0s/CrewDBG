"""General Analysis crew - prompt-driven, flexible analysis workflow."""

from __future__ import annotations

from crewai import Crew, Task, Process

from crewdbg.agents import BinaryAnalystFactory
from crewdbg.tools import create_all_tools
from crewdbg.tools.bridge_client import BridgeClient
from crewdbg.knowledge.manager import KnowledgeManager

import yaml
from pathlib import Path


def _load_tasks_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "tasks.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


class GeneralAnalysisCrew:
    """General-purpose analysis crew.

    Uses a single Binary Analyst agent with ALL tools available,
    driven entirely by the user's prompt. Best for ad-hoc queries
    that don't fit a specific workflow.
    """

    def __init__(
        self,
        bridge_client: BridgeClient,
        pdf_paths: list[str] | None = None,
        llm=None,
    ):
        self.bridge_client = bridge_client
        self.llm = llm

        knowledge_sources = None
        if pdf_paths:
            km = KnowledgeManager()
            knowledge_sources = km.get_pdf_sources(pdf_paths)

        # General agent gets ALL tools
        all_tools = create_all_tools(bridge_client)
        self.analyst = BinaryAnalystFactory.create(
            bridge_client, knowledge_sources=knowledge_sources, llm=llm
        )
        # Override tools with the full set
        self.analyst.tools = all_tools

    def kickoff(self, prompt: str, context: str = "{}") -> str:
        """Run the general analysis crew."""
        tasks_config = _load_tasks_config()
        inputs = {"prompt": prompt, "context": context}

        analysis_task = Task(
            description=tasks_config["general_analysis_task"]["description"].format(**inputs),
            expected_output=tasks_config["general_analysis_task"]["expected_output"],
            agent=self.analyst,
        )

        crew = Crew(
            agents=[self.analyst],
            tasks=[analysis_task],
            process=Process.sequential,
            verbose=True,
        )

        result = crew.kickoff()
        return str(result)
