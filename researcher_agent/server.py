# researcher_agent/server.py

import logging
import os
import sys

import httpx
import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
# from a2a.server.tasks import InMemoryPushNotifier
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
)
from dotenv import load_dotenv

from researcher_agent.researcher_agent import ResearcherAgent # Import for supported types
from researcher_agent.agent_executor import ResearcherAgentExecutor # Import our executor

# Load environment variables
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MissingAPIKeyError(Exception):
    """Exception for missing API key."""


def main():
    """Starts the Researcher Agent server."""
    host = "localhost"
    port = 5001 # Matches the orchestrator's .env

    try:
        # Check for API key (required for the core agent logic)
        if not os.getenv("GOOGLE_API_KEY"):
            # NOTE: We allow the key to be empty, as the canvas provides it, 
            # but we print a warning if it's not explicitly set here.
            logger.warning("GOOGLE_API_KEY environment variable not set. Assuming runtime environment will provide it.")
            

        capabilities = AgentCapabilities(streaming=False, pushNotifications=False)
        skill = AgentSkill(
            id="perform_web_research",
            name="Web Research Tool",
            description="Performs in-depth research on any given topic using Google Search.",
            tags=["research", "search", "web"],
            examples=["Find the latest trends in renewable energy.", "What is the capital of Finland?"],
        )
        
        agent_card = AgentCard(
            name="Research_Analyst_Agent",
            description="An expert agent that performs web research and summarizes findings for downstream agents.",
            url=f"http://{host}:{port}/",
            version="1.0.0",
            defaultInputModes=["text"],
            defaultOutputModes=["text"],
            capabilities=capabilities,
            skills=[skill],
        )

        # Initialize the A2A server components
        httpx_client = httpx.AsyncClient()
        request_handler = DefaultRequestHandler(
            agent_executor=ResearcherAgentExecutor(),
            task_store=InMemoryTaskStore(),
            # push_notifier=InMemoryPushNotifier(httpx_client),
        )
        
        # Build the Starlette application
        server = A2AStarletteApplication(
            agent_card=agent_card, http_handler=request_handler
        )

        logger.info(f"Starting Researcher Agent server at http://{host}:{port}")
        uvicorn.run(server.build(), host=host, port=port)

    except Exception as e:
        logger.error(f"An error occurred during server startup: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
