import json
import os
from typing import Any, Dict, Optional, Protocol
from pydantic import BaseModel


class AgentProfile(BaseModel):
    name: str
    description: str
    instructions: str
    skills: list[str] = []
    metadata: dict[str, Any] = {}


class ProfileProvider(Protocol):
    async def get_profile(self, name: str) -> Optional[AgentProfile]:
        ...


class JSONProfileProvider:
    def __init__(self, path: str):
        self.path = path

    async def get_profile(self, name: str) -> Optional[AgentProfile]:
        if not os.path.exists(self.path):
            return None
        with open(self.path, "r") as f:
            data = json.load(f)
        
        profile_data = data.get("profiles", {}).get(name)
        if not profile_data:
            return None
        return AgentProfile(**profile_data)


class ProfileManager:
    """Centralized manager for agent profiles and configurations."""
    def __init__(self, provider: ProfileProvider):
        self.provider = provider

    async def get_profile(self, name: str) -> AgentProfile:
        profile = await self.provider.get_profile(name)
        if not profile:
            raise ValueError(f"Profile '{name}' not found.")
        return profile
