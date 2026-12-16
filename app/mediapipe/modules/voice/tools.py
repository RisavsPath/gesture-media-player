"""
tools.py

A small, explicitly whitelisted tool-execution layer -- a lightweight,
in-process approximation of MCP's "LLM proposes a tool call -> app
validates -> app executes" flow. This is NOT the full external MCP
protocol/server; it exists so voice_assistant.py never executes arbitrary
text the model produces.

The model is instructed (see voice_assistant.py's system prompt) to reply
with a line in the exact form:

    TOOL:<name>:<argument>

for any of the whitelisted tools below. Any other reply is treated as
plain conversational text and is only ever spoken/displayed, never
executed.
"""

import datetime
import re
import subprocess
import sys
import webbrowser
from urllib.parse import urlsplit

from app.mediapipe.utils.logger import get_logger

log = get_logger(__name__)

_TOOL_PATTERN = re.compile(r"^TOOL:(?P<name>\w+):(?P<arg>.*)$")


# The model picks the argument, so Windows only starts programs from this list.
WINDOWS_APPS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "file explorer": "explorer.exe",
}


def _open_app(arg):
    if sys.platform == "win32":
        program = WINDOWS_APPS.get(arg.lower())
        if program is None:
            return f"I can only open {', '.join(WINDOWS_APPS)}."
        subprocess.Popen([program])
    else:
        subprocess.run(["open", "-a", arg], check=False)
    return f"Opening {arg}."


def _open_url(arg):
    # Other schemes, such as file:, can start local programs.
    if urlsplit(arg).scheme not in ("http", "https"):
        return "I can only open web addresses."
    webbrowser.open(arg)
    return f"Opening {arg}."


def _get_time(_arg=None):
    return datetime.datetime.now().strftime("It is %H:%M.")


TOOLS = {
    "open_app": _open_app,
    "open_url": _open_url,
    "get_time": _get_time,
}

TOOL_DESCRIPTIONS = (
    "TOOL:open_app:<application name> -- opens an application"
    + (f" (one of: {', '.join(WINDOWS_APPS)})" if sys.platform == "win32" else "") + "\n"
    "TOOL:open_url:<url> -- opens a URL in the default browser\n"
    "TOOL:get_time: -- reports the current time"
)


def try_execute_tool_call(model_reply):
    """
    Parameters
    ----------
    model_reply : str

    Returns
    -------
    str or None
        The tool's result string if `model_reply` matched a whitelisted
        tool-call pattern, otherwise None (caller should treat the reply
        as plain text).
    """
    match = _TOOL_PATTERN.match(model_reply.strip())
    if not match:
        return None

    name = match.group("name")
    arg = match.group("arg").strip()

    handler = TOOLS.get(name)
    if handler is None:
        log.warning("model requested unknown tool: %s", name)
        return f"(Unknown tool requested: {name})"

    try:
        return handler(arg)
    except Exception:
        log.exception("tool %s failed", name)
        return f"(Tool {name} failed.)"
