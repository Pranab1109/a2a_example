# blog_generator_agent/agent_executor.py

import logging
import os
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import (
    InternalError,
    Part,
    TaskState,
    TextPart,
    UnsupportedOperationError,
)
from a2a.utils.errors import ServerError
from blog_generator_agent.blog_generator_agent import BlogGeneratorAgent 

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BlogGeneratorAgentExecutor(AgentExecutor):
    """
    Handles the execution lifecycle for the Blog Generator Agent A2A task.
    """

    def __init__(self):
        # Initialize the core blog generation logic
        self.agent = BlogGeneratorAgent()

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        if not context.task_id or not context.context_id:
            raise ValueError("RequestContext must have task_id and context_id")
        if not context.message:
            raise ValueError("RequestContext must have a message")

        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        
        # Start the task flow
        if not context.current_task:
            await updater.submit()
        await updater.start_work()

        # The query is the research summary from the previous agent
        query = context.get_user_input()
        logger.info(f"Blog Generator received summary (first 50 chars): {query[:50]}...")
        
        try:
            # Stream the response from the core agent
            async for item in self.agent.stream(query):
                is_task_complete = item["is_task_complete"]
                content = item["content"]
                parts = [Part(root=TextPart(text=content))]

                if is_task_complete:
                    # Final result: add artifact and complete the task
                    await updater.add_artifact(
                        parts,
                        # CRITICAL: The artifact name must match what the orchestrator expects
                        name="final_blog_post", 
                    )
                    await updater.complete()
                    break
                else:
                    # Update status for intermediate progress
                    await updater.update_status(
                        TaskState.working,
                        message=updater.new_agent_message(parts),
                    )

        except Exception as e:
            logger.error(f"An error occurred while executing blog generation: {e}")
            await updater.fail(
                error=InternalError(message=f"Blog Generation Execution Failed: {str(e)}")
            )
            raise ServerError(error=InternalError()) from e

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Cancel operation is not supported for this simple agent."""
        raise ServerError(error=UnsupportedOperationError())
