# blog_generator_agent/server.py

import logging
import os
import sys

import httpx
import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryPushNotifier, InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
)
from dotenv import load_dotenv

from blog_generator_agent.blog_generator_agent import BlogGeneratorAgent 
from blog_generator_agent.agent_executor import BlogGeneratorAgentExecutor 

# Load environment variables
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    """Starts the Blog Generator Agent server."""
    host = "localhost"
    port = 5002 # Matches the orchestrator's .env

    try:
        # Check for API key
        if not os.getenv("GOOGLE_API_KEY"):
            logger.warning("GOOGLE_API_KEY environment variable not set. Assuming runtime environment will provide it.")
            

        capabilities = AgentCapabilities(streaming=False, pushNotifications=False)
        skill = AgentSkill(
            id="generate_blog_post",
            name="Professional Blog Writer",
            description="Transforms a research summary into a publishable Markdown blog post.",
            tags=["content", "writing", "markdown"],
            examples=["Write a blog post about the summary of 'AI in 2024'"],
        )
        
        agent_card = AgentCard(
            name="Blog_Copywriter_Agent",
            description="An expert content generator that creates high-quality, structured blog posts from raw data.",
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
            agent_executor=BlogGeneratorAgentExecutor(),
            task_store=InMemoryTaskStore(),
            push_notifier=InMemoryPushNotifier(httpx_client),
        )
        
        # Build the Starlette application
        server = A2AStarletteApplication(
            agent_card=agent_card, http_handler=request_handler
        )

        logger.info(f"Starting Blog Generator Agent server at http://{host}:{port}")
        uvicorn.run(server.build(), host=host, port=port)

    except Exception as e:
        logger.error(f"An error occurred during server startup: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
