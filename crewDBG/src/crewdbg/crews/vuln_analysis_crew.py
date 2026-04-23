"""Vulnerability Analysis crew - workflow for finding and characterizing vulnerabilities."""

from __future__ import annotations

from crewai import Crew, Task, Process

from crewdbg.agents import BinaryAnalystFactory, VulnResearcherFactory
from crewdbg.tools.bridge_client import BridgeClient
from crewdbg.knowledge.manager import KnowledgeManager

import yaml
from pathlib import Path


def _load_tasks_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "tasks.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


class VulnAnalysisCrew:
    """Vulnerability analysis workflow.

    Sequential pipeline:
    1. Recon (Binary Analyst) - Map the binary and crash context
    2. Vuln Characterization (Vuln Researcher) - Classify and assess exploitability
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

        self.binary_analyst = BinaryAnalystFactory.create(
            bridge_client, knowledge_sources=knowledge_sources, llm=llm
        )
        self.vuln_researcher = VulnResearcherFactory.create(
            bridge_client, knowledge_sources=knowledge_sources, llm=llm
        )

    def kickoff(self, prompt: str, context: str = "{}") -> str:
        """Run the vulnerability analysis crew."""
        tasks_config = _load_tasks_config()
        inputs = {"prompt": prompt, "context": context}

        recon_task = Task(
            description=tasks_config["recon_task"]["description"].format(**inputs),
            expected_output=tasks_config["recon_task"]["expected_output"],
            agent=self.binary_analyst,
        )

        vuln_task = Task(
            description=tasks_config["vuln_characterization_task"]["description"].format(**inputs),
            expected_output=tasks_config["vuln_characterization_task"]["expected_output"],
            agent=self.vuln_researcher,
            context=[recon_task],
        )

        crew = Crew(
            agents=[self.binary_analyst, self.vuln_researcher],
            tasks=[recon_task, vuln_task],
            process=Process.sequential,
            verbose=True,
        )

        result = crew.kickoff()
        return str(result)
