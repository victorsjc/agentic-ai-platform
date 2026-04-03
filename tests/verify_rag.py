
import asyncio
from unittest.mock import MagicMock
from app.examples.rag.graph import create_agentic_rag_graph
from app.examples.rag.models import RAGState
from langchain_core.messages import HumanMessage

async def test_rag_flow():
    # 1. Setup Mock LLM
    llm = MagicMock()
    
    # Mock behavior for grader: first time 'no', second time 'yes'
    # Mock behavior for rewriter: returns optimized query
    # Mock behavior for generator: returns final answer
    
    async def mock_complete(messages, **kwargs):
        content = messages[-1]["content"]
        if "Is the context relevant" in content:
            # Check for a marker we'll inject in the retriever mock
            if "attempt 2" in content.lower():
                return {"choices": [{"message": {"content": '{"relevance": "yes", "reason": "found it"}'}}]}
            return {"choices": [{"message": {"content": '{"relevance": "no", "reason": "insufficient"}'}}]}
        
        if "Optimize the following question" in content:
            return {"choices": [{"message": {"content": "Optimized query for attempt 2"}}]}
            
        if "Answer the question based ONLY" in content:
            return {"choices": [{"message": {"content": "The final answer based on KB."}}]}
            
        return {"choices": [{"message": {"content": "General response"}}]}

    llm.complete = mock_complete

    # 2. Build Graph
    graph = create_agentic_rag_graph(llm)

    # 3. Execution
    inputs = {
        "messages": [HumanMessage(content="Explain reward hacking.")],
        "context": {"tenant_id": "test"},
        "attempt_count": 0,
        "documents": []
    }
    
    print("--- Starting Agentic RAG Flow ---")
    async for output in graph.astream(inputs):
        for node, data in output.items():
            print(f"Node: {node}")
            if "relevance_score" in data:
                print(f"  Relevance: {data['relevance_score']}")
            if "attempt_count" in data:
                print(f"  Attempts: {data['attempt_count']}")

if __name__ == "__main__":
    asyncio.run(test_rag_flow())
