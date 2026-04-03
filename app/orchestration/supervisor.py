# app/orchestration/supervisor.py
"""Supervisor agent — the central router of the multi-agent system."""
from __future__ import annotations

from typing import Literal

import structlog
from langchain_core.messages import SystemMessage
from langchain_core.output_parsers.openai_functions import JsonOutputFunctionsParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from app.guardrails.pipeline import GuardrailPipeline
from app.llm.litellm_provider import LiteLLMProvider
from app.orchestration.state import AgentState

log = structlog.get_logger(__name__)


def create_supervisor(
    llm: LiteLLMProvider,
    workers: list[str],
    system_prompt: str,
    guardrails: GuardrailPipeline | None = None,
):
    """
    Creates a supervisor node that routes the task between workers.
    
    Exits with "__end__" when the task is complete.
    """
    
    options = ["FINISH"] + workers
    
    # Simple function definition for the LLM to choose the next route
    function_def = {
        "name": "route",
        "description": "Select the next worker to involve or finish the task.",
        "parameters": {
            "type": "object",
            "properties": {
                "next": {
                    "anyOf": [
                        {"enum": options},
                    ],
                }
            },
            "required": ["next"],
        },
    }

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder(variable_name="messages"),
        (
            "system",
            "Given the conversation above, who should act next?"
            " Or should we FINISH? Select one of: {options}",
        ),
    ]).partial(options=str(options), workers=", ".join(workers))

    async def supervisor_node(state: AgentState) -> dict:
        log.info("supervisor.run", workers=workers)

        # 1. Inter-Agent Guardrail (ASI07)
        if guardrails:
            # Check the whole conversation for potential security leaks before routing
            history_text = "\n".join([f"{m.type}: {m.content}" for m in state["messages"]])
            res = await guardrails.check_inter_agent(history_text, {"context": "supervisor_routing"})
            if not res.passed:
                log.warning("supervisor.security_block", reason=res.reason)
                return {"next": "__end__", "messages": [SystemMessage(content=f"SECURITY BLOCK: {res.reason}")]}
        
        # We need to bridge to LiteLLM again
        # This time using function calling (tool calling) style
        
        llm_messages = []
        # Convert LangChain Prompt to list of dicts for LiteLLM
        formatted_prompt = await prompt.ainvoke(state)
        for m in formatted_prompt.to_messages():
            role = "user"
            if m.type == "ai": role = "assistant"
            elif m.type == "system": role = "system"
            llm_messages.append({"role": role, "content": m.content})

        resp = await llm.complete(
            messages=llm_messages,
            tenant_id=state["context"].get("tenant_id", "default"),
            session_id=state["context"].get("session_id", "default"),
            tools=[{"type": "function", "function": function_def}],
            tool_choice={"type": "function", "function": {"name": "route"}}
        )

        # Extract 'next' from the tool call content
        # LiteLLM returns tool calls in result['content'] if it's a stringified list of tool calls
        # (Based on our LiteLLMProvider implementation)
        import json
        try:
            # Our LiteLLMProvider stringifies tool calls if content is empty
            tool_calls = json.loads(resp["content"].replace("'", '"'))
            route_call = tool_calls[0]["function"]["arguments"]
            if isinstance(route_call, str):
                route_call = json.loads(route_call)
            goto = route_call.get("next", "FINISH")
        except Exception:
            log.error("supervisor.route_parse_error", content=resp["content"])
            goto = "FINISH"

        if goto == "FINISH":
            goto = "__end__"
            
        log.info("supervisor.route.selected", next=goto)
        return {"next": goto}

    return supervisor_node
