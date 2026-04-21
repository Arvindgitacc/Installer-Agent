"""
agent.py — The Agentic Loop using Groq (FREE LLM API)
"""

import os
import json
from groq import Groq
from typing import Optional

from tools import TOOL_DEFINITIONS, execute_tool


SYSTEM_PROMPT = """You are an intelligent app installation assistant. 
Your job is to help users install, uninstall, search, and manage applications 
on their computer through natural conversation.

STRICT WORKFLOW — follow this order every time:
1. Call get_system_info() first to understand the OS and available package managers.
2. Call check_app_installed() to see if the app already exists.
3. If unsure of the exact package name, call search_packages() to find it.
4. Call install_app() / uninstall_app() with the confirmed package name.
5. Report the result clearly to the user.

Rules:
- Never assume a package manager — always confirm from get_system_info().
- Never install without checking first — the user might already have it.
- If installation fails, suggest alternative package managers or names.
- Be concise and friendly. Show the actual command being run so the user can learn.
- For GUI apps on macOS, prefer brew_cask over brew formula.
"""


class AppInstallerAgent:
    def __init__(self, api_key: Optional[str] = None, model: str = "llama-3.3-70b-versatile"):
        self.client = Groq(
            api_key=api_key or os.environ.get("GROQ_API_KEY")
        )
        self.model = model
        self.conversation_history: list[dict] = []
        self.max_iterations = 10

    def reset(self):
        self.conversation_history = []

    def chat(self, user_message: str) -> str:
        self.conversation_history.append({
            "role": "user",
            "content": user_message,
        })

        for iteration in range(self.max_iterations):
            # Call Groq with tools
            response = self.client.chat.completions.create(
                model=self.model,
                messages=self.conversation_history,
                tools=self._convert_tools_to_groq_format(),
                tool_choice="auto",
                temperature=0.3,
            )

            message = response.choices[0].message
            assistant_content = message.content or ""
            
            # Check if there are tool calls
            if message.tool_calls:
                # Append assistant's message with tool calls
                self.conversation_history.append({
                    "role": "assistant",
                    "content": assistant_content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        }
                        for tc in message.tool_calls
                    ]
                })
                
                # Execute each tool call
                tool_results = []
                for tool_call in message.tool_calls:
                    tool_name = tool_call.function.name
                    tool_input = json.loads(tool_call.function.arguments)
                    tool_id = tool_call.id
                    
                    print(f"\n  🔧  Calling tool: {tool_name}")
                    print(f"      Input: {json.dumps(tool_input, indent=6)}")
                    
                    result_json = execute_tool(tool_name, tool_input)
                    print(f"      Result: {result_json[:300]}{'...' if len(result_json) > 300 else ''}")
                    
                    tool_results.append({
                        "tool_call_id": tool_id,
                        "role": "tool",
                        "name": tool_name,
                        "content": result_json,
                    })
                
                # Append tool results
                for result in tool_results:
                    self.conversation_history.append(result)
                
                # Continue loop to let model use tool results
                continue
            
            # No tool calls - we have final response
            if assistant_content:
                self.conversation_history.append({
                    "role": "assistant",
                    "content": assistant_content,
                })
                return assistant_content
            
            # If we get here, something unexpected happened
            break
        
        return "Agent reached maximum iteration limit."

    def _convert_tools_to_groq_format(self):
        """Convert Claude-style tool definitions to Groq format."""
        groq_tools = []
        for tool in TOOL_DEFINITIONS:
            groq_tools.append({
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["input_schema"]
                }
            })
        return groq_tools