import os
import asyncio
from langgraph.graph import StateGraph, END
from a2a.client import A2AClient, A2ACardResolver
from a2a.types import Task, TextPart, Message, Role, AgentCard, SendMessageRequest, SendMessageResponse, SendMessageSuccessResponse, MessageSendParams, Part
# Removed: from a2a.utils import get_agent_text_artifact
from client.orchestrator_state import OrchestratorState
from typing import Any # Added for generic Task structure
import httpx
import uuid 
import json


def get_agent_text_artifact(task: Any, artifact_name: str) -> str:
    """
    Mocks the A2A utility to extract the text content of a named artifact 
    from the Task's final response message.
    
    NOTE: This placeholder assumes the final text result is the primary content 
    of the last message in the task's message history.
    """
    if not hasattr(task, 'artifacts') or not task.artifacts:
        return f"Error: Task has no messages to inspect for artifact '{artifact_name}'."

    # The last message should contain the agent's final response/artifact.
    last_message = None
    for artifact in task.artifacts[::-1]:
        if artifact.name==artifact_name:
            last_message = artifact
            break
    
    if not last_message:
        return f"Error: Text artifact '{artifact_name}' not found in the final message."
    # last_message = task.artifacts[-1] 
    # print("Task: ",task)
    # print("\nText: ",task.artifacts[-1].parts[0].root.text)
    # print()
    # Look for a TextPart in the message parts.
    
    for part in last_message.parts:
        if isinstance(part, Part):
            return part.root.text
            
        # In a real A2A system, DataPart metadata might be checked here for 
        # the specific artifact_name. For simplicity, we return the first text part.

    return f"Error: Text artifact '{artifact_name}' not found in the final message."


# --- 1. A2A Client Setup and Tools (Refactored for async discovery) ---

class A2AOrchestrationTools:
    """A collection of A2A functions wrapped as LangGraph nodes."""
    
    def __init__(self, researcher_card: AgentCard, blog_card: AgentCard, http_client: httpx.AsyncClient):
        self.http_client = http_client
        self.researcher_card = researcher_card
        self.blog_card = blog_card
        
        # Initialize the actual A2A Clients
        self.researcher_client: A2AClient = A2AClient(
            agent_card=self.researcher_card, 
            httpx_client=self.http_client
        )
        self.blog_generator_client: A2AClient = A2AClient(
            agent_card=self.blog_card,
            httpx_client=self.http_client
        )

    @staticmethod
    async def create(researcher_url: str, blog_url: str):
        """Async factory method to handle agent discovery and return a configured instance."""
        print("Initializing A2A Card Resolver and discovering remote agents...")
        
        # Use AsyncClient since get_agent_card must be awaited
        http_client = httpx.AsyncClient(timeout=100.0) 
        
        try:
            # 1. Initialize and resolve the Researcher Agent
            researcher_resolver = A2ACardResolver(
                httpx_client=http_client,
                base_url=researcher_url,
            )
            researcher_card: AgentCard = await researcher_resolver.get_agent_card() 
            
            # 2. Initialize and resolve the Blog Generator Agent
            blog_generator_resolver = A2ACardResolver(
                httpx_client=http_client,
                base_url=blog_url,
            )
            blog_card: AgentCard = await blog_generator_resolver.get_agent_card()
            
            print(f"✅ Discovery Complete!")
            print(f"   Researcher Agent Name: {researcher_card.name}")
            print(f"   Blog Generator Agent Name: {blog_card.name}")

            # Instantiate the actual tool class after successful discovery
            return A2AOrchestrationTools(researcher_card, blog_card, http_client)
            
        except Exception as e:
            # Close the async client on failure
            await http_client.aclose()
            raise ConnectionError(f"Failed to discover one or more A2A Agents. Ensure all agents are running. Error: {e}")


    async def call_researcher(self, state: OrchestratorState) -> OrchestratorState:
        """
        LangGraph Node: Calls the Remote Researcher Agent with the user_topic.
        """
        print(f"\n--- Calling Researcher Agent ({self.researcher_card.name}) with Topic: {state['user_topic']} ---")
        
        # 1. Prepare the A2A Message Request using the required structure
        message_id = str(uuid.uuid4())
        # Use existing task_id if present, otherwise start a new one
        task_id = state.get('researcher_task_id') or str(uuid.uuid4()) 
        context_id = "research_blog_flow"

        payload: Dict[str, Any] = {
            "message": {
                "role": "user",
                "parts": [{"type": "text", "text": state['user_topic']}],
                "messageId": message_id,
                "taskId": task_id,
                "contextId": context_id,
            },
        }

        # Validate the inner payload structure and create the final request object
        message_request = SendMessageRequest(
            id=message_id, 
            params=MessageSendParams.model_validate(payload)
        )

        # 2. Send the message and get a SendMessageResponse back
        send_response: SendMessageResponse = await self.researcher_client.send_message(message_request)
        
        # 3. Extract the Task object from the SendMessageResponse
        if (
            isinstance(send_response.root, SendMessageSuccessResponse) 
            and isinstance(send_response.root.result, Task)
        ):
            task: Task = send_response.root.result
        else:
            print(f"ERROR: Researcher Agent returned failure: {send_response}")
            # Raise an error to stop the LangGraph workflow
            raise RuntimeError("Researcher Agent failed to return a valid Task object.")
        
        # 4. Extract the artifact (assumed to be named 'research_summary' by the remote agent)
        research_summary = get_agent_text_artifact(task, 'research_summary')
        
        print(f"--- Researcher Summary Received (first 50 chars): {research_summary[:50]}... ---")
        
        # 5. Update the state
        return OrchestratorState(
            researcher_task_id=task.id,
            research_summary=research_summary,
            latest_message="RESEARCH_COMPLETE"
        )

    async def call_blog_generator(self, state: OrchestratorState) -> OrchestratorState:
        """
        LangGraph Node: Calls the Remote Blog Generator Agent with the research summary.
        """
        print(f"\n--- Calling Blog Generator Agent ({self.blog_card.name}) with Research Summary ---")
        
        # 1. Prepare the A2A Message Request using the required structure
        message_id = str(uuid.uuid4())
        # Use existing task_id if present, otherwise start a new one
        task_id = state.get('blog_task_id') or str(uuid.uuid4())
        context_id = "research_blog_flow"

        payload: Dict[str, Any] = {
            "message": {
                "role": "user",
                "parts": [{"type": "text", "text": state['research_summary']}],
                "messageId": message_id,
                "taskId": task_id,
                "contextId": context_id,
            },
        }

        # Validate the inner payload structure and create the final request object
        message_request = SendMessageRequest(
            id=message_id, 
            params=MessageSendParams.model_validate(payload)
        )

        # 2. Send the message and get a SendMessageResponse back
        send_response: SendMessageResponse = await self.blog_generator_client.send_message(message_request)

        # 3. Extract the Task object from the SendMessageResponse
        if (
            isinstance(send_response.root, SendMessageSuccessResponse) 
            and isinstance(send_response.root.result, Task)
        ):
            task: Task = send_response.root.result
        else:
            print(f"ERROR: Blog Generator Agent returned failure: {send_response}")
            raise RuntimeError("Blog Generator Agent failed to return a valid Task object.")
        
        # 4. Extract the artifact (assumed to be named 'final_blog_post' by the remote agent)
        final_blog_post = get_agent_text_artifact(task, 'final_blog_post')
        
        print(f"--- Blog Post Received (first 50 chars): {final_blog_post[:50]}... ---")
        
        # 5. Update the state
        return OrchestratorState(
            blog_task_id=task.id,
            final_blog_post=final_blog_post,
            latest_message="BLOG_COMPLETE"
        )


# --- 2. LangGraph Definition (Modified to run async setup) ---

# FIX: Changed to async def to allow it to be awaited by run_orchestrator.py
async def build_orchestrator(
    researcher_url: str, 
    blog_generator_url: str,
):
    """
    Builds and compiles the LangGraph workflow.
    
    The agent discovery is now run asynchronously via await.
    """
    # FIX: Use await instead of asyncio.run() to keep the operation in the main loop
    a2a_tools = await A2AOrchestrationTools.create(researcher_url, blog_generator_url)
    
    workflow = StateGraph(OrchestratorState)

    # 1. Define Nodes: Map the A2A calls to graph nodes
    # LangGraph now recognizes these are async functions
    workflow.add_node("research", a2a_tools.call_researcher) 
    workflow.add_node("generate_blog", a2a_tools.call_blog_generator)

    # 2. Set the Entry Point
    workflow.set_entry_point("research")

    # 3. Define Edges: Simple linear flow
    workflow.add_edge("research", "generate_blog")
    workflow.add_edge("generate_blog", END)
    
    return workflow.compile()
