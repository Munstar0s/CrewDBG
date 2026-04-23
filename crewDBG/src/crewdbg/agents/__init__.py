"""Agent factory classes for CrewDBG analysis."""

from crewdbg.agents.exploit_analyst import ExploitAnalystFactory
from crewdbg.agents.malware_analyst import MalwareAnalystFactory
from crewdbg.agents.vuln_researcher import VulnResearcherFactory
from crewdbg.agents.binary_analyst import BinaryAnalystFactory
from crewdbg.agents.rop_specialist import ROPSpecialistFactory

__all__ = [
    "ExploitAnalystFactory",
    "MalwareAnalystFactory",
    "VulnResearcherFactory",
    "BinaryAnalystFactory",
    "ROPSpecialistFactory",
]
