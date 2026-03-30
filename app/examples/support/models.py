from datetime import datetime
from typing import Annotated, Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class SupportTicket(BaseModel):
    """Information about the opened user ticket."""
    id: str = Field(..., description="Unique ticket identifier")
    user_id: str = Field(..., description="ID of the user who opened the ticket")
    subject: str = Field(..., description="Subject of the ticket")
    description: str = Field(..., description="Full description of the issue")
    category: Optional[str] = Field(None, description="Initial category (if any)")
    priority: str = Field("medium", description="Ticket priority")
    created_at: datetime = Field(default_factory=datetime.now)


class SupportProfile(BaseModel):
    """Configuration for a specific support profile."""
    name: str = Field(..., description="Profile name (e.g., technical, financial)")
    description: str = Field(..., description="What this profile handles")
    skills: List[str] = Field(default_factory=list, description="List of skill IDs available")
    kb_namespaces: List[str] = Field(default_factory=list, description="Namespaces for RAG search")
    instructions: str = Field(..., description="System prompt instructions for this profile")


from typing import Annotated, Any, Dict, List, Optional, Sequence, TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class SupportState(TypedDict):
    """Shared state for the support multi-agent graph, aligned with AgentState."""
    ticket: SupportTicket
    profile: Optional[SupportProfile]
    messages: Annotated[Sequence[BaseMessage], add_messages]
    plan: Optional[str]
    result: Optional[str]
    is_reviewed: bool
    review_feedback: Optional[str]
    metadata: Dict[str, Any]
    next_step: str
