# researcher_agent/researcher_agent.py

import os
from typing import AsyncIterable, Dict, Any


class ResearcherAgent:
    """
    The core agent responsible for performing research using Google Search grounding
    and generating a detailed summary for the Blog Generator.
    """
    
    # Supported content types for the A2A Agent Card
    SUPPORTED_CONTENT_TYPES = ["text/plain"]
    
    def __init__(self):
        # We don't need a heavy setup here, as we'll be making a direct API call
        # in the stream method using the required structure.
        pass

    async def stream(self, query: str) -> AsyncIterable[Dict[str, Any]]:
        """
        Performs the research task by calling the Gemini API with grounding.
        Since this is a one-shot research task for A2A, it yields only the final result.
        """
        
        system_prompt = (
            "You are an expert research analyst. Your task is to write a comprehensive, "
            "well-structured research summary based on the provided topic. Use the Google "
            "Search tool to find up-to-date and authoritative information. The summary "
            "must be formatted in Markdown and be suitable for a professional blog post "
            "generator to use as source material."
        )

        # A2A API Key is not set here, it's provided by the canvas environment
        api_key = os.getenv("GOOGLE_API_KEY", "") 
        model_name = "gemini-2.5-flash-preview-05-20"
        
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"

        payload = {
            "contents": [{ "parts": [{ "text": query }] }],
            "tools": [{ "google_search": {} }],
            "systemInstruction": {
                "parts": [{ "text": system_prompt }]
            },
        }

        # Simplified synchronous API call wrapped in an async function
        # NOTE: For real-world A2A, using an async HTTP client is preferred
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, timeout=60)
                response.raise_for_status() 
                
            result = response.json()
            # Extract the text content
            text_content = result.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")

            if not text_content:
                text_content = "ERROR: Research failed to produce text content."
                
            print("GOOGLE RESPONSE: ", text_content[:50])
            # Yield the final result (simulating the end of the stream)
            yield {
                "is_task_complete": True,
                "require_user_input": False,
                "content": text_content,
            }

        except httpx.HTTPError as e:
            error_message = f"HTTP Error during Gemini API call: {e}. Response: {getattr(e.response, 'text', 'N/A')}"
            yield {
                "is_task_complete": True,
                "require_user_input": False,
                "content": error_message,
            }
        except Exception as e:
            error_message = f"An unexpected error occurred during research: {e}"
            yield {
                "is_task_complete": True,
                "require_user_input": False,
                "content": error_message,
            }
