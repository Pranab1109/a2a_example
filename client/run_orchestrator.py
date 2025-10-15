# run_orchestrator.py

import asyncio
import os
from dotenv import load_dotenv
from rich.console import Console

from client.orchestrator_agent import build_orchestrator
from client.orchestrator_state import OrchestratorState


load_dotenv()
console = Console()

# --- Configuration ---
# NOTE: Ensure these ports match your running remote agents
RESEARCHER_AGENT_URL = os.getenv("RESEARCHER_URL", "http://localhost:5001")
BLOG_GENERATOR_AGENT_URL = os.getenv("BLOG_GENERATOR_URL", "http://localhost:5002")
# ---------------------

# The main runner function MUST be asynchronous (async def)
async def run_orchestrator():
    """
    Main orchestration logic.
    """
    console.print("[bold green]Building LangGraph Orchestrator and discovering agents...[/bold green]")
    try:
        # 1. FIX: Await the build_orchestrator call, as it must now be an async function
        # to correctly handle async agent discovery within the main event loop.
        app = await build_orchestrator(RESEARCHER_AGENT_URL, BLOG_GENERATOR_AGENT_URL)
        console.print("[bold green]Graph built successfully![/bold green]")
    except Exception as e:
        console.print(f"[bold red]Failed to initialize orchestrator or agents:[/bold red] {e}")
        return

    # 2. Get user input
    user_topic = console.input(
        "[bold cyan]Enter the topic you want a blog post about: [/bold cyan]"
    )
    if not user_topic:
        console.print("[bold yellow]No topic entered. Exiting.[/bold yellow]")
        return

    # 3. Define initial state
    initial_state = OrchestratorState(user_topic=user_topic, latest_message="START")
    
    console.print("\n[bold magenta]Starting Orchestration (Research -> Generate Blog)...[/bold magenta]")

    # 4. Invoke the graph asynchronously using ainvoke()
    # Since the graph contains async nodes, it must be run this way.
    try:
        final_state: OrchestratorState = await app.ainvoke(initial_state)

        # 5. Output the final result
        console.print("\n" + "="*50)
        console.print("[bold green]✅ Orchestration Complete![/bold green]")
        console.print("="*50)
        console.print("[bold yellow]Final Blog Post:[/bold yellow]")
        console.print(final_state['final_blog_post'])
        console.print("="*50)

    except Exception as e:
        console.print(f"\n[bold red]FATAL ERROR during orchestration:[/bold red] {e}")
        # Optionally, print the state leading up to the error
        # console.print(f"State at failure: {final_state.get('latest_message')}")


if __name__ == "__main__":
    # The execution must call asyncio.run() on the async function
    try:
        asyncio.run(run_orchestrator())
    except RuntimeError as e:
        console.print(f"[bold red]Error executing run_orchestrator:[/bold red] {e}")
        console.print("Hint: If you see 'Event loop is closed', ensure you are using a clean Python environment or check for conflicting libraries.")
