# orchestrator_state.py

from typing import TypedDict, Optional

class OrchestratorState(TypedDict):
    """
    The state dictionary used by the LangGraph workflow.
    
    This state tracks the user's input, the outputs of the intermediate agents, 
    and the task IDs used for communication with the remote agents.
    """
    
    # User-provided topic
    user_topic: str
    
    # Output from the Researcher Agent
    research_summary: Optional[str]
    
    # Output from the Blog Generator Agent
    final_blog_post: Optional[str]
    
    # A2A task ID for the Researcher conversation
    researcher_task_id: Optional[str]

    # A2A task ID for the Blog Generator conversation
    blog_task_id: Optional[str]

    # Status message to log the latest step
    latest_message: str
