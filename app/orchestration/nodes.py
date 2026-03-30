from typing import Any, Dict, Optional
from langchain_core.messages import BaseMessage
from app.llm.litellm_provider import LiteLLMProvider


class BaseNode:
    """Base class for LangGraph nodes."""
    def __init__(self, llm: LiteLLMProvider):
        self.llm = llm


class ReviewNode(BaseNode):
    """Reusable node for reviewing agent outputs."""
    async def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        response = state.get("response") or state.get("messages")[-1].content
        
        prompt = f"""Review the following content for quality and accuracy.
Return JSON with 'approved' (bool) and 'feedback' (string).

Content:
{response}
"""
        res = await self.llm.complete(
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )
        
        import json
        review = json.loads(res["choices"][0]["message"]["content"])
        
        return {
            "is_reviewed": True,
            "is_approved": review.get("approved", False),
            "review_feedback": review.get("feedback", ""),
        }
