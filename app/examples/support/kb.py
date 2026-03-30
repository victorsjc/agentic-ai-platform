import json
import os
from typing import List, Optional
from langchain_core.tools import Tool
from app.skills.manager import SkillsManager


class KnowledgeBaseTool:
    """Simulates a RAG tool for specific KB namespaces."""
    def __init__(self, namespaces: List[str]):
        self.namespaces = namespaces

    def search(self, query: str) -> str:
        """Search in the knowledge base."""
        # This is a mock implementation for the example.
        # In a real scenario, this would call ChromaDB or another vector store.
        results = [
            f"[KB:{ns}] Relevant document for '{query}': 'Always ensure the device is plugged in before diagnosis.' "
            for ns in self.namespaces
        ]
        return "\n".join(results)


def get_support_tools(profile_name: str, skills_manager: SkillsManager) -> List[Tool]:
    """Load tools dynamically based on the support profile."""
    # 1. Load config
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    with open(config_path, "r") as f:
        config = json.load(f)

    profile_cfg = config["profiles"].get(profile_name, config["profiles"]["general"])
    
    tools = []
    
    # 2. Add KB Tool (RAG)
    kb_tool = KnowledgeBaseTool(profile_cfg["kb_namespaces"])
    tools.append(Tool(
        name="search_knowledge_base",
        func=kb_tool.search,
        description=f"Search in the customer support knowledge base for: {', '.join(profile_cfg['kb_namespaces'])}"
    ))

    # 3. Add Profile-specific skills (placeholders for the example)
    for skill in profile_cfg["skills"]:
        tools.append(Tool(
            name=skill,
            func=lambda q, s=skill: f"[Skill:{s}] Executed action for '{q}'",
            description=f"Automated skill to handle {skill}"
        ))

    return tools
