# 🤖 App Installer Agent


An AI-powered CLI agent that installs, removes, and manages applications through natural conversation.

## ✨ Features

- 🗣️ **Natural Language** - "install spotify", "do I have python?"
- 🔧 **6 Tools** - Complete app management
- 💻 **Cross-platform** - Windows, macOS, Linux
- 📦 **10+ Package Managers** - brew, winget, apt, pip, npm, etc.
- 🔄 **Agentic Loop** - LLM calls tools, sees results, decides next steps
- 🆓 **Free** - Works with Groq free tier or local Ollama

## 🚀 Quick Start

### Using Groq (Cloud - Free)

```bash
# Install
pip install groq

# Set API key
export GROQ_API_KEY=your_key_here  # or: set GROQ_API_KEY=your_key_here

# Run
python main.py


================================================================================
APP INSTALLER AGENT ARCHITECTURE (ASCII DIAGRAMS)
================================================================================

--------------------------------------------------------------------------------
1. FILE ARCHITECTURE (Component Connections)
--------------------------------------------------------------------------------
The fundamental dependency structure between your python files.

┌─────────────┐       ┌─────────────┐       ┌─────────────┐
│   main.py   │ ───→  │   agent.py  │ ───→  │   tools.py  │
│ (CLI Chat Loop)     (Agent Loop &)        (Tool Impls &)
│ (User Input/Output)   (Claude API)        (OS Commands)
└─────────────┘       └─────────────┘       └─────────────┘


--------------------------------------------------------------------------------
2. AGENTIC LOOP FLOW (LLM Call Cycle)
--------------------------------------------------------------------------------
A detailed visualization of the interaction loop between the agent and the LLM.

      START
        │
┌───────▼─────────────┐
│ main.py: Receive User Message   │
└───────┬─────────────┘
        │
┌───────▼─────────────┐
│ agent.py: Build API request     │
│ (with history + tools list)     │
└───────┬─────────────┘
        │
┌───────▼─────────────┐
│ LLM API (Claude)           │
└───────┬─────────────┘
        │
       < >
      < ? >  <--- LLM stop_reason decision
       < >
      /   \
(No, end_turn) (Yes, tool_use)
    /       \
┌───▼──┐ ┌───▼────┐
│ agent.py│ │tools.py│ (Execute specific tool,
│ (Extract│ │ (OS cmds) e.g., run brew info)
│ Text)   │ └─┬──────┘
└───┬──┐      │
    │     ┌───▼───────┐
┌───▼──┐ │agent.py   │
│main.py│ │ (Append   │
│(Show  │ │ result to │
│Msg)   │ │ history)  │
└───┬──┘ └─┬───────┘
    │         │
    │────────<─┘
    │
    ▼
   END


--------------------------------------------------------------------------------
3. TOOL EXECUTION FLOW (Tool Selector & Execution)
--------------------------------------------------------------------------------
How the generic request for a tool is dispatched and executed.

        START
          │
┌─────────▼──────────┐
│agent.py: Request Specific Tool     │
│ (e.g., install_app)               │
└─────────┬──────────┘
          │
┌─────────▼──────────┐
│tools.py: Dispatcher & Registry    │
└─┬──┬──┬─┘
  │  │  │
┌─▼┐┌─▼┐┌─▼┐  <--- Individual tool implementations
│Info│ │Sear│ │Inst│  (e.g., list_apps, install_cask)
└─┬┘└─┬┘└─┬┘
  │  │  │
┌─▼──▼──▼─────┐
│ OS SYSTEM   │ (Execution Layer:
│ (execution) │  Shell, brew, apt, etc.)
└─────┬───────┘
      │
┌─────▼────────┐
│agent.py: Receive Tool Result      │
└─────┬────────┘
      │
     END