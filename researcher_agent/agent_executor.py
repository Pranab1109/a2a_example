# researcher_agent/agent_executor.py
import os
import logging
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import (
    Part,
    InternalError,
    TaskState,
    TextPart,
    UnsupportedOperationError,
)
from a2a.utils.errors import ServerError
from researcher_agent.researcher_agent import ResearcherAgent # Import our core agent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ResearcherAgentExecutor(AgentExecutor):
    """
    Handles the execution lifecycle for the Researcher Agent A2A task.
    """

    def __init__(self):
        # Initialize the core research logic
        self.agent = ResearcherAgent()

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        if not context.task_id or not context.context_id:
            raise ValueError("RequestContext must have task_id and context_id")
        if not context.message:
            raise ValueError("RequestContext must have a message")

        print("task_id: ", context.task_id)
        print("context_id: ", context.context_id)
        # Initialize A2A task update handlers
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        
        # Start the task flow
        if not context.current_task:
            await updater.submit()
        await updater.start_work()

        # Extract the user's research query from the context
        query = context.get_user_input()
        print("\nQuery: ", query)
        logger.info(f"Researcher received query: {query[:50]}...")
        
        try:
            # Stream the response from the core agent
            async for item in self.agent.stream(query):
                # The core agent is designed to yield only one 'complete' item
                print("Item: ", item)
                is_task_complete = item["is_task_complete"]
                require_user_input = item["require_user_input"]
                content = item["content"]
                print(content)
                parts = [Part(root=TextPart(text=content))]

                if not is_task_complete and not require_user_input:
                    await updater.update_status(
                        TaskState.working,
                        message=updater.new_agent_message(parts),
                    )
                elif require_user_input:
                    await updater.update_status(
                        TaskState.input_required,
                        message=updater.new_agent_message(parts),
                    )
                    break
                else:
                    await updater.add_artifact(
                        parts,
                        name="research_summary",
                    )
                    await updater.complete()
                    break


        except Exception as e:
            logger.error(f"An error occurred while executing research: {e}")
            # Ensure the task is marked as failed on error
            raise ServerError(error=InternalError()) from e

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Cancel operation is not supported for this simple agent."""
        raise ServerError(error=UnsupportedOperationError())
