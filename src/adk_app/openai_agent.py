"""
Custom OpenAI agent framework with function calling.
Replacement for Google ADK LlmAgent.
"""

import os
import json
import logging
from typing import List, Dict, Any, Callable, Optional
from openai import OpenAI

logger = logging.getLogger(__name__)


class OpenAIAgent:
    """
    Custom agent framework using OpenAI function calling.
    Replacement for Google ADK LlmAgent.

    Features:
    - Function calling (OpenAI native)
    - Multi-turn conversations
    - Tool execution
    - Error handling and retries
    """

    def __init__(
        self,
        name: str,
        model: str,
        instruction: str,
        global_instruction: str,
        tools: List[Dict[str, Any]],
        tool_functions: Optional[Dict[str, Callable]] = None,
    ):
        """
        Initialize the OpenAI agent.

        Args:
            name: Agent name
            model: OpenAI model ID (e.g., "gpt-4o-mini")
            instruction: Agent-specific instructions
            global_instruction: Global system instructions
            tools: List of OpenAI function schemas
            tool_functions: Dict mapping function names to callable functions
        """
        self.name = name
        self.model = model
        self.system_prompt = f"{global_instruction}\n\n{instruction}"
        self.tools = tools
        self.tool_functions = tool_functions or {}
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    def run(
        self,
        messages: List[Dict[str, str]],
        max_iterations: int = 10
    ) -> Dict[str, Any]:
        """
        Execute agent with function calling.

        Args:
            messages: Conversation history as list of {role, content} dicts
            max_iterations: Maximum number of tool call iterations

        Returns:
            Dict with role, content, and optional tool_calls
        """
        # Prepare messages with system prompt
        full_messages = [
            {"role": "system", "content": self.system_prompt}
        ] + messages

        iteration = 0
        while iteration < max_iterations:
            try:
                # OpenAI function calling
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=full_messages,
                    tools=self.tools if self.tools else None,
                    tool_choice="auto" if self.tools else None,
                )

                message = response.choices[0].message

                # If no tool calls, return final response
                if not message.tool_calls:
                    return {
                        "role": "assistant",
                        "content": message.content or "",
                        "finish_reason": response.choices[0].finish_reason,
                    }

                # Execute tool calls
                logger.info(f"Agent calling {len(message.tool_calls)} tool(s)")

                # Add assistant message with tool calls to history
                full_messages.append({
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": tc.type,
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            }
                        }
                        for tc in message.tool_calls
                    ]
                })

                # Execute each tool call
                for tool_call in message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)

                    logger.info(f"Calling function: {function_name} with args: {function_args}")

                    # Execute the function
                    if function_name in self.tool_functions:
                        try:
                            result = self.tool_functions[function_name](**function_args)
                            tool_result = json.dumps(result, ensure_ascii=False)
                        except Exception as e:
                            logger.error(f"Tool {function_name} failed: {e}", exc_info=True)
                            tool_result = json.dumps({"error": str(e)})
                    else:
                        logger.error(f"Unknown function: {function_name}")
                        tool_result = json.dumps({"error": f"Unknown function: {function_name}"})

                    # Add tool result to conversation
                    full_messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": tool_result,
                    })

                iteration += 1

            except Exception as e:
                logger.error(f"Agent execution error: {e}", exc_info=True)
                return {
                    "role": "assistant",
                    "content": f"I encountered an error: {str(e)}",
                    "error": str(e),
                }

        # Max iterations reached
        logger.warning(f"Agent reached max iterations ({max_iterations})")
        return {
            "role": "assistant",
            "content": "I've reached the maximum number of tool calls. Please try rephrasing your request.",
            "max_iterations_reached": True,
        }

    def stream(
        self,
        messages: List[Dict[str, str]],
    ):
        """
        Stream agent responses (for future implementation).

        Args:
            messages: Conversation history

        Yields:
            Response chunks
        """
        # Prepare messages with system prompt
        full_messages = [
            {"role": "system", "content": self.system_prompt}
        ] + messages

        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=full_messages,
                tools=self.tools if self.tools else None,
                tool_choice="auto" if self.tools else None,
                stream=True,
            )

            for chunk in stream:
                yield chunk

        except Exception as e:
            logger.error(f"Streaming error: {e}", exc_info=True)
            yield {"error": str(e)}
