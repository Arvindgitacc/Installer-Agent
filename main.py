"""
main.py — CLI entry point for the App Installer Agent (FREE Groq version)
"""

import os
import sys
from agent import AppInstallerAgent


BANNER = """
╔══════════════════════════════════════════════════════╗
║           App Installer Agent  (FREE - Groq)        ║
║  No credit card needed — just natural conversation   ║
╚══════════════════════════════════════════════════════╝

Commands:
  Type any natural language request to install/manage apps.
  Type 'reset'  to clear conversation history.
  Type 'quit' or Ctrl+C to exit.
"""


def main():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        print("    GROQ_API_KEY environment variable not set.")
        print("\n    Get your FREE key at: https://console.groq.com")
        print("    Then run: set GROQ_API_KEY=your_key_here")
        sys.exit(1)

    print(BANNER)
    print(f"Using Groq's free LLM (llama-3.3-70b)\n")

    agent = AppInstallerAgent(api_key=api_key)

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\nGoodbye! ")
            break

        if not user_input:
            continue

        if user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye! ")
            break

        if user_input.lower() == "reset":
            agent.reset()
            print("✅  Conversation history cleared.")
            continue

        print("\nAgent: thinking...\n")

        try:
            response = agent.chat(user_input)
            print(f"\nAgent: {response}")
        except Exception as e:
            print(f"\n  Error: {e}")
            print("    Check your API key and try again.")


if __name__ == "__main__":
    main()