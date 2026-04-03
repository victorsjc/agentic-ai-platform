# app/orchestration/worker.py
"""Worker agent implementation — specialized executors of tasks."""
from __future__ import annotations

import structlog
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import create_react_agent

from app.guardrails.pipeline import GuardrailPipeline
from app.llm.litellm_provider import LiteLLMProvider
from app.orchestration.state import AgentState
from app.skills.manager import SkillsManager

log = structlog.get_logger(__name__)


def create_worker(
    llm: LiteLLMProvider,
    skills: SkillsManager,
    name: str,
    system_prompt: str,
    guardrails: GuardrailPipeline | None = None,
):
    """
    Creates a specialized worker node for the LangGraph.
    
    A worker is a ReAct agent that:
      1. Receives the current state.
      2. Executes its logic (using tools if needed).
      3. Returns the update to the state.
    """
    
    async def worker_node(state: AgentState) -> dict:
        log.info("worker.run", name=name)
        
        # Get all tools available for this worker
        tools = await skills.get_all_tools()
        
        # We wrap the LiteLLM provider into a LangChain-compatible object
        # Since LiteLLMProvider already returns completions, we use it directly
        # with a simple partial if needed, but here we'll assume a wrapper
        # exists or we build a small one.
        
        # For LangGraph create_react_agent, we need an object with .bind_tools()
        # and .invoke() /.ainvoke().
        
        # Let's create a minimal wrapper for LiteLLM to work with LangChain
        from langchain_core.language_models.chat_models import BaseChatModel
        from langchain_core.outputs import ChatResult, ChatGeneration
        from langchain_core.messages import AIMessage
        
        class LiteLLMChatModel(BaseChatModel):
            def _generate(self, messages, stop=None, run_manager=None, **kwargs):
                raise NotImplementedError("Use ainvoke")
            
            async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
                # Convert LangChain messages to LiteLLM format
                llm_messages = []
                for m in messages:
                    role = "user"
                    if m.type == "ai": role = "assistant"
                    elif m.type == "system": role = "system"
                    elif m.type == "tool": role = "tool"
                    llm_messages.append({"role": role, "content": m.content})
                
                resp = await llm.complete(
                    messages=llm_messages,
                    tenant_id=state["context"].get("tenant_id", "default"),
                    session_id=state["context"].get("session_id", "default"),
                    **kwargs
                )
                
                ai_msg = AIMessage(content=resp["content"])
                return ChatResult(generations=[ChatGeneration(message=ai_msg)])
            
            @property
            def _llm_type(self) -> str:
                return "litellm-managed"

        model = LiteLLMChatModel()
        
        # In a real scenario, we'd use a more robust wrapper like langchain_community.chat_models.ChatLiteLLM
        # but here we keep it integrated with our LiteLLMProvider for cost tracking.
        
        # 1. Input Guardrail (ASI01, ASI06)
        if guardrails:
            # We check the last message or the whole history
            last_user_msg = next((m for m in reversed(state["messages"]) if m.type == "human"), None)
            if last_user_msg:
                res = await guardrails.check_input(last_user_msg.content, {"agent": name})
                if not res.passed:
                    return {
                        "messages": [AIMessage(content=f"SECURITY BLOCK: {res.reason}")],
                        "next": "supervisor"
                    }

        agent_executor = create_react_agent(model, tools, state_modifier=system_prompt)
        result = await agent_executor.ainvoke(state)

        # 2. Output Guardrail (ASI05, ASI10)
        last_msg = result["messages"][-1]
        if guardrails:
            res = await guardrails.check_output(last_msg.content, {"agent": name})
            if not res.passed:
                last_msg.content = f"SECURITY BLOCK (Output): {res.reason}"
        last_msg.content = f"[{name}]: {last_msg.content}"
        
        return {
            "messages": [last_msg],
            # We explicitly finish the worker turn and let the supervisor decide next
            "next": "supervisor" 
        }

    return worker_node
