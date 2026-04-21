"""
tools.py — All tool implementations for the App Installer Agent.

Each function maps 1-to-1 with a tool definition sent to Claude.
The agent calls these functions when Claude requests a tool use.
"""

import platform
import subprocess
import shutil
import json
from typing import Optional


# ─── helpers ──────────────────────────────────────────────────────────────────

def _run(cmd: list[str], check: bool = False) -> tuple[int, str, str]:
    """Run a shell command and return (returncode, stdout, stderr)."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return 1, "", "Command timed out after 120 seconds."
    except FileNotFoundError:
        return 1, "", f"Command not found: {cmd[0]}"
    except Exception as e:
        return 1, "", str(e)


# ─── tool functions ────────────────────────────────────────────────────────────

def get_system_info() -> dict:
    """
    Returns the current OS, architecture, and available package managers.
    Claude calls this first so it knows which package manager to use.
    """
    os_name = platform.system()          # 'Linux', 'Darwin', 'Windows'
    arch    = platform.machine()         # 'x86_64', 'arm64', etc.
    release = platform.release()

    package_managers: list[str] = []

    checks = {
        "brew":   ["brew", "--version"],
        "apt":    ["apt-get", "--version"],
        "dnf":    ["dnf", "--version"],
        "yum":    ["yum", "--version"],
        "snap":   ["snap", "--version"],
        "pip":    ["pip", "--version"],
        "pip3":   ["pip3", "--version"],
        "npm":    ["npm", "--version"],
        "winget": ["winget", "--version"],
        "choco":  ["choco", "--version"],
        "scoop":  ["scoop", "--version"],
    }

    for pm, cmd in checks.items():
        if shutil.which(cmd[0]):
            rc, _, _ = _run(cmd)
            if rc == 0:
                package_managers.append(pm)

    return {
        "os": os_name,
        "release": release,
        "architecture": arch,
        "available_package_managers": package_managers,
        "note": "Use the most appropriate package manager for this OS.",
    }


def check_app_installed(app_name: str) -> dict:
    """
    Checks whether an application is already installed on the system.
    Returns installed=True/False and how it was detected.
    """
    # 1. Check if the binary exists in PATH
    binary = shutil.which(app_name) or shutil.which(app_name.lower())
    if binary:
        return {"installed": True, "method": "found in PATH", "path": binary}

    os_name = platform.system()

    # 2. OS-specific checks
    if os_name == "Darwin":
        # Check /Applications for macOS .app bundles
        rc, out, _ = _run(["find", "/Applications", "-maxdepth", "2",
                            "-iname", f"*{app_name}*.app"])
        if rc == 0 and out:
            return {"installed": True, "method": "found in /Applications", "path": out.split("\n")[0]}

        # brew list
        rc, out, _ = _run(["brew", "list", "--formula"])
        if rc == 0 and app_name.lower() in out.lower():
            return {"installed": True, "method": "homebrew formula", "path": ""}

        rc, out, _ = _run(["brew", "list", "--cask"])
        if rc == 0 and app_name.lower() in out.lower():
            return {"installed": True, "method": "homebrew cask", "path": ""}

    elif os_name == "Linux":
        # dpkg
        rc, out, _ = _run(["dpkg", "-s", app_name.lower()])
        if rc == 0 and "installed" in out.lower():
            return {"installed": True, "method": "dpkg (apt)", "path": ""}

        # snap
        rc, out, _ = _run(["snap", "list"])
        if rc == 0 and app_name.lower() in out.lower():
            return {"installed": True, "method": "snap", "path": ""}

    elif os_name == "Windows":
        rc, out, _ = _run(["winget", "list", "--name", app_name])
        if rc == 0 and app_name.lower() in out.lower():
            return {"installed": True, "method": "winget", "path": ""}

    return {"installed": False, "method": "not found", "path": ""}


def search_packages(query: str, package_manager: Optional[str] = None) -> dict:
    """
    Searches for packages matching a query string.
    Returns a list of candidate package names so Claude can pick the right one.
    """
    os_name = platform.system()

    # Auto-select package manager if not given
    if not package_manager:
        if os_name == "Darwin" and shutil.which("brew"):
            package_manager = "brew"
        elif os_name == "Linux":
            package_manager = "apt" if shutil.which("apt-cache") else "snap"
        elif os_name == "Windows":
            package_manager = "winget"

    results: list[str] = []

    if package_manager == "brew":
        rc, out, _ = _run(["brew", "search", query])
        if rc == 0:
            results = [l for l in out.splitlines() if l and not l.startswith("==>")]

    elif package_manager in ("apt", "apt-get"):
        rc, out, _ = _run(["apt-cache", "search", query])
        if rc == 0:
            results = [l.split(" - ")[0] for l in out.splitlines() if l][:20]

    elif package_manager == "snap":
        rc, out, _ = _run(["snap", "find", query])
        if rc == 0:
            lines = out.splitlines()[1:]  # skip header
            results = [l.split()[0] for l in lines if l][:20]

    elif package_manager == "winget":
        rc, out, _ = _run(["winget", "search", query])
        if rc == 0:
            lines = out.splitlines()[2:]  # skip header rows
            results = [l.split()[0] for l in lines if l][:20]

    return {
        "query": query,
        "package_manager": package_manager,
        "candidates": results[:15],
        "count": len(results),
    }


def install_app(app_name: str, package_manager: str, use_sudo: bool = False) -> dict:
    """
    Installs an application using the specified package manager.
    Returns success/failure and the full command output.
    """
    os_name = platform.system()

    commands: dict[str, list[str]] = {
        "brew":    ["brew", "install", app_name],
        "brew_cask": ["brew", "install", "--cask", app_name],
        "apt":     (["sudo", "apt-get", "install", "-y", app_name]
                    if use_sudo else ["apt-get", "install", "-y", app_name]),
        "apt-get": (["sudo", "apt-get", "install", "-y", app_name]
                    if use_sudo else ["apt-get", "install", "-y", app_name]),
        "dnf":     (["sudo", "dnf", "install", "-y", app_name]
                    if use_sudo else ["dnf", "install", "-y", app_name]),
        "snap":    ["snap", "install", app_name],
        "pip":     ["pip", "install", app_name],
        "pip3":    ["pip3", "install", app_name],
        "npm":     ["npm", "install", "-g", app_name],
        "winget": ["winget", "install", "--id", app_name, "-e", "--accept-package-agreements"],
        "choco":   ["choco", "install", app_name, "-y"],
        "scoop":   ["scoop", "install", app_name],
    }

    if package_manager not in commands:
        return {
            "success": False,
            "package_manager": package_manager,
            "app": app_name,
            "error": f"Unsupported package manager: {package_manager}. "
                     f"Supported: {list(commands.keys())}",
        }

    cmd = commands[package_manager]
    rc, stdout, stderr = _run(cmd)
    success = rc == 0

    return {
        "success": success,
        "app": app_name,
        "package_manager": package_manager,
        "command": " ".join(cmd),
        "stdout": stdout[-2000:] if stdout else "",   # trim very long output
        "stderr": stderr[-1000:] if stderr else "",
        "return_code": rc,
    }


def uninstall_app(app_name: str, package_manager: str, use_sudo: bool = False) -> dict:
    """
    Removes an installed application.
    """
    commands: dict[str, list[str]] = {
        "brew":    ["brew", "uninstall", app_name],
        "apt":     (["sudo", "apt-get", "remove", "-y", app_name]
                    if use_sudo else ["apt-get", "remove", "-y", app_name]),
        "apt-get": (["sudo", "apt-get", "remove", "-y", app_name]
                    if use_sudo else ["apt-get", "remove", "-y", app_name]),
        "snap":    ["snap", "remove", app_name],
        "pip":     ["pip", "uninstall", "-y", app_name],
        "pip3":    ["pip3", "uninstall", "-y", app_name],
        "npm":     ["npm", "uninstall", "-g", app_name],
        "winget":  ["winget", "uninstall", "--id", app_name, "-e"],
        "choco":   ["choco", "uninstall", app_name, "-y"],
        "scoop":   ["scoop", "uninstall", app_name],
    }

    if package_manager not in commands:
        return {"success": False, "error": f"Unsupported package manager: {package_manager}"}

    cmd = commands[package_manager]
    rc, stdout, stderr = _run(cmd)

    return {
        "success": rc == 0,
        "app": app_name,
        "package_manager": package_manager,
        "command": " ".join(cmd),
        "stdout": stdout[-2000:],
        "stderr": stderr[-1000:],
        "return_code": rc,
    }


def list_installed_apps(package_manager: str, filter_term: Optional[str] = None) -> dict:
    """
    Lists all apps installed via a given package manager.
    Optionally filters by a search term.
    """
    commands: dict[str, list[str]] = {
        "brew":    ["brew", "list"],
        "apt":     ["dpkg", "--get-selections"],
        "apt-get": ["dpkg", "--get-selections"],
        "snap":    ["snap", "list"],
        "pip":     ["pip", "list"],
        "pip3":    ["pip3", "list"],
        "npm":     ["npm", "list", "-g", "--depth=0"],
        "winget":  ["winget", "list"],
        "choco":   ["choco", "list", "--local-only"],
        "scoop":   ["scoop", "list"],
    }

    if package_manager not in commands:
        return {"success": False, "error": f"Unsupported: {package_manager}"}

    rc, stdout, stderr = _run(commands[package_manager])
    if rc != 0:
        return {"success": False, "package_manager": package_manager, "error": stderr}

    apps = [line for line in stdout.splitlines() if line]

    if filter_term:
        apps = [a for a in apps if filter_term.lower() in a.lower()]

    return {
        "success": True,
        "package_manager": package_manager,
        "apps": apps[:50],   # cap at 50 for readability
        "total": len(apps),
        "filter": filter_term,
    }


# ─── tool registry (sent to Claude API as `tools` parameter) ──────────────────

TOOL_DEFINITIONS = [
    {
        "name": "get_system_info",
        "description": (
            "Returns the operating system name, architecture, and the list of "
            "package managers currently available on the system (e.g. brew, apt, "
            "pip, snap, winget). Always call this first so you know which package "
            "manager to use."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "check_app_installed",
        "description": (
            "Checks whether an application is already installed on the system. "
            "Returns installed=True/False. Call this before installing to avoid "
            "re-installing something that already exists."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "app_name": {
                    "type": "string",
                    "description": "The name of the application to check, e.g. 'git', 'node', 'vscode'.",
                }
            },
            "required": ["app_name"],
        },
    },
    {
        "name": "search_packages",
        "description": (
            "Searches for packages whose name or description matches the query. "
            "Returns a list of candidate package names. Use this when you are "
            "unsure of the exact package name (e.g. user says 'install spotify' "
            "but the exact cask name might be 'spotify' or 'spotify-client')."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "A keyword to search for, e.g. 'spotify', 'text editor'.",
                },
                "package_manager": {
                    "type": "string",
                    "description": "Package manager to search in. Inferred from OS if omitted.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "install_app",
        "description": (
            "Installs an application using the specified package manager. "
            "Always check if the app is already installed before calling this. "
            "Use the exact package name returned by search_packages."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "app_name": {
                    "type": "string",
                    "description": "The exact package name to install.",
                },
                "package_manager": {
                    "type": "string",
                    "description": "Package manager to use: brew, brew_cask, apt, snap, pip, pip3, npm, winget, choco, scoop.",
                },
                "use_sudo": {
                    "type": "boolean",
                    "description": "Whether to prepend sudo (Linux/apt only). Default false.",
                    "default": False,
                },
            },
            "required": ["app_name", "package_manager"],
        },
    },
    {
        "name": "uninstall_app",
        "description": "Removes an installed application using the specified package manager.",
        "input_schema": {
            "type": "object",
            "properties": {
                "app_name": {
                    "type": "string",
                    "description": "The exact package name to remove.",
                },
                "package_manager": {
                    "type": "string",
                    "description": "Package manager that was used to install it.",
                },
                "use_sudo": {
                    "type": "boolean",
                    "description": "Whether to prepend sudo (Linux/apt only). Default false.",
                    "default": False,
                },
            },
            "required": ["app_name", "package_manager"],
        },
    },
    {
        "name": "list_installed_apps",
        "description": (
            "Lists all applications installed via a given package manager. "
            "Supports an optional filter term."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "package_manager": {
                    "type": "string",
                    "description": "Package manager to list from.",
                },
                "filter_term": {
                    "type": "string",
                    "description": "Optional keyword to filter the output.",
                },
            },
            "required": ["package_manager"],
        },
    },
]


# ─── dispatcher — maps tool name → function call ──────────────────────────────

TOOL_FUNCTIONS = {
    "get_system_info":   lambda inp: get_system_info(),
    "check_app_installed": lambda inp: check_app_installed(**inp),
    "search_packages":   lambda inp: search_packages(**inp),
    "install_app":       lambda inp: install_app(**inp),
    "uninstall_app":     lambda inp: uninstall_app(**inp),
    "list_installed_apps": lambda inp: list_installed_apps(**inp),
}


def execute_tool(tool_name: str, tool_input: dict) -> str:
    """
    Executes a tool by name and returns the result as a JSON string.
    This is the single entry point called by the agent loop.
    """
    if tool_name not in TOOL_FUNCTIONS:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})
    try:
        result = TOOL_FUNCTIONS[tool_name](tool_input)
        return json.dumps(result, indent=2)
    except TypeError as e:
        return json.dumps({"error": f"Invalid tool arguments: {e}"})
    except Exception as e:
        return json.dumps({"error": f"Tool execution failed: {e}"})
