import json
from typing import Any, Dict, List
from app.core.profiles import ProfileManager, JSONProfileProvider, AgentProfile
from app.examples.support.models import SupportProfile, SupportState
from app.llm.litellm_provider import LiteLLMProvider


class SupportOrchestrator:
    """Analyzes the ticket and plans the next action."""
    def __init__(self, llm_provider: LiteLLMProvider, profile_manager: ProfileManager):
        self.llm = llm_provider
        self.profile_manager = profile_manager

    async def __call__(self, state: SupportState) -> Dict[str, Any]:
        """Orchestrates the support ticket analysis."""
        ticket_desc = f"Subject: {state['ticket'].subject}\nDescription: {state['ticket'].description}"
        
        # 1. LLM Call to select profile
        profiles_info = "technical, financial, general"
        prompt = f"""Analyze the support ticket below and select the best profile from: {profiles_info}.
Return ONLY the JSON with 'profile_name' and a short 'plan'.

Ticket:
{ticket_desc}
"""
        response = await self.llm.complete(
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response["choices"][0]["message"]["content"])
        profile_name = result.get("profile_name", "general")
        
        # 2. Get profile from manager
        agent_profile = await self.profile_manager.get_profile(profile_name)
        selected_profile = SupportProfile(
            name=agent_profile.name,
            description=agent_profile.description,
            skills=agent_profile.skills,
            kb_namespaces=agent_profile.metadata.get("kb_namespaces", []),
            instructions=agent_profile.instructions
        )
        
        return {
            "profile": selected_profile,
            "plan": result.get("plan", "Generic assistance"),
            "next_step": "worker"
        }


class SupportWorker:
    """Executes the plan using tools and knowledge bases."""
    def __init__(self, llm_provider: LiteLLMProvider):
        self.llm = llm_provider

    async def __call__(self, state: SupportState) -> Dict[str, Any]:
        """Performs the support task."""
        prompt = f"""You are executing a support task.
Profile: {state['profile'].name}
Instructions: {state['profile'].instructions}
Plan: {state['plan']}

Ticket: {state['ticket'].subject} - {state['ticket'].description}

Generate the final response to the user.
"""
        response = await self.llm.complete(
            messages=[{"role": "user", "content": prompt}]
        )
        
        return {
            "result": response["choices"][0]["message"]["content"],
            "next_step": "reviewer"
        }


# Note: SupportReviewer is now replaced by the core ReviewNode in graph.py
