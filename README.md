# Interactive Graphs Skill for Claude Desktop (Gateway & Multi-Diagram Ready)

A Claude Skill (`SKILL.md`) paired with a local **FastMCP 3.x MCP App** (`graph_canvas_server.py`) that renders Gemini-style inline interactive diagrams, step-by-step flow walkthroughs, and interactive bar/line charts directly inside chat.

Designed for **Claude Desktop running through a Third-Party Gateway** (with models like **DeepSeek-V4.1-Flash**), where native first-party interactive visuals are unavailable.

## Features
- **Multiple diagrams per response & chat:** Each `render_diagram` tool call mounts an independent sandboxed iframe inline.
- **Interactive graph exploration:** Click nodes to inspect details/formulas, flip LR/TB layouts, pan & zoom, export SVG, and trigger **Ask deeper** follow-ups back into chat.
- **Step-by-step playback:** Play/pause/scrub through multi-step algorithm and architecture flows with animated active edges.
- **Interactive charts:** Bar and line charts with clickable inspection notes.
- **Gateway-safe JSON handling:** Compact tool schemas minimize context/KV-cache usage and tolerate stringified JSON arguments from proxy adapters.

## Installation

### 1. Clone directly into Claude's skills directory
**Windows (PowerShell):**
```powershell
git clone https://github.com/Parag-Y-26/interactive-graphs-skill.git "$env:USERPROFILE\.claude\skills\interactive-graphs"
```

**macOS / Linux:**
```bash
git clone https://github.com/Parag-Y-26/interactive-graphs-skill.git ~/.claude/skills/interactive-graphs
```

### 2. Install Python dependencies
```bash
pip install -r ~/.claude/skills/interactive-graphs/requirements.txt
```

### 3. Register the MCP App in `claude_desktop_config.json`
- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "graph-canvas": {
      "command": "python",
      "args": [
        "C:/Users/YOUR_USERNAME/.claude/skills/interactive-graphs/mcp_server/graph_canvas_server.py"
      ]
    }
  }
}
```

*(If using a virtual environment, set `"command"` to your `.venv/Scripts/python.exe` or `.venv/bin/python`.)*

### 4. Restart Claude Desktop & Test
Fully quit and relaunch Claude Desktop, then try:
> *"Explain how MoE routing and KV cache compression work in DeepSeek-V4.1-Flash. Use multiple interactive diagrams: one for the architecture, one step-by-step token flow, and one chart comparing KV cache footprint."*
