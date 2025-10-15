# blog_generator_agent/blog_generator_agent.py
from typing import AsyncIterable, Dict, Any
import httpx
import os
class BlogGeneratorAgent:
    """
    The core agent responsible for taking a research summary and generating
    a high-quality, professional blog post in Markdown format.
    """
    
    # Supported content types for the A2A Agent Card
    SUPPORTED_CONTENT_TYPES = ["text/plain"]
    
    def __init__(self):
        # Initialization logic is minimal for a direct API call agent
        pass

    async def stream(self, query: str) -> AsyncIterable[Dict[str, Any]]:
        """
        Generates the final blog post by calling the Gemini API.
        The query contains the detailed research summary.
        """
        
        system_prompt = (
            "You are a professional blog copywriter. Your task is to take the provided research "
            "summary and transform it into an engaging, comprehensive blog post. "
            "The post must be in clear, clean **Markdown** format, including a compelling title "
            "(using an H1 heading) and well-organized sections (using H2 headings). "
            "Do NOT include the original summary in the final output. Focus on readability and tone."
        )

        api_key = os.getenv("GOOGLE_API_KEY", "") 
        model_name = "gemini-2.5-flash-preview-05-20"
        
        # The prompt is constructed to clearly instruct the model based on the input summary
        user_prompt = f"Write a professional blog post based ONLY on the following research summary:\n\n---\n{query}"

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"

        payload = {
            "contents": [{ "parts": [{ "text": user_prompt }] }],
            "systemInstruction": {
                "parts": [{ "text": system_prompt }]
            },
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, timeout=60)
                response.raise_for_status() 
                
            result = response.json()
            
            # Extract the text content
            text_content = result.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")

            if not text_content:
                text_content = "ERROR: Blog generation failed to produce text content."
                
            # Yield the final result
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
            error_message = f"An unexpected error occurred during blog generation: {e}"
            yield {
                "is_task_complete": True,
                "require_user_input": False,
                "content": error_message,
            }
