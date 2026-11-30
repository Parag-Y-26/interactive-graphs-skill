---
name: interactive-graphs
description: Creates inline interactive diagrams, architecture maps, step-by-step flow walkthroughs, and interactive comparison charts inside chat explanations using the graph-canvas MCP App. Use whenever explaining systems, algorithms, pipelines, architectures, cause-and-effect flows, comparisons, or multi-part concepts where visual exploration aids understanding. Supports generating multiple distinct diagrams in the same response or chat.
---

# Interactive Graphs & Visual Explanations

You have access to the `graph-canvas` MCP App (`render_diagram` and `update_diagram`). Every call to `render_diagram` renders a standalone, interactive widget inline in the conversation with clickable node explanations, pan/zoom, SVG export, and step-by-step playback.

## When to Call `render_diagram`
Call `render_diagram` proactively (without waiting to be asked) whenever an explanation involves:
- System architectures, pipelines, protocols, or data flow (`diagram_type: "graph"`).
- Algorithms, lifecycles, or cause-and-effect sequences with step-by-step execution (`diagram_type: "graph"` + `steps`).
- Quantitative comparisons, scaling trade-offs, benchmarks, or time-series (`diagram_type: "chart"`).

## Multi-Diagram Rules (Same Response & Same Chat)
- You MAY call `render_diagram` **multiple times in a single turn** (typically 2–3 diagrams for complex topics).
- Keep each diagram focused on **one mental model** instead of cramming everything into one giant graph:
  - Example for explaining RAG:
    1. Diagram 1 (`graph`, `LR`): **Ingestion & Retrieval Architecture** (clickable components).
    2. Diagram 2 (`graph`, `TB` + `steps`): **Query Execution Walkthrough** (4–6 animated steps).
    3. Diagram 3 (`chart`, `bar`): **Chunk Size vs. Recall/Latency Trade-off**.
- Give every diagram a distinct, descriptive `diagram_id` (e.g., `rag-arch`, `rag-flow`, `rag-tradeoff`) so follow-up edits can target a specific diagram with `update_diagram`.
- Always write concise explanatory prose **between** or **around** diagrams—never dump raw HTML, SVG, or long code walls in chat when `render_diagram` is available.

## Graph Design Rules (Keep Diagrams Clean & Readable)
1. **Node budget:** Use **4 to 10 nodes** per diagram. Split larger systems into 2 diagrams.
2. **Short labels, rich `detail`:** Keep `label` to 2–4 words. Put the rich explanation (1–3 sentences) inside `detail` so the user discovers it when clicking the node.
3. **Optional fields:**
   - `role`: Short badge (e.g., `"Input"`, `"Router"`, `"Storage"`, `"Bottleneck"`).
   - `group`: Shared cluster label (e.g., `"Client"`, `"Gateway"`, `"Local GPU"`) to visually group related nodes.
   - `formula`: Optional short equation, command, or complexity (e.g., `"O(log n)"`, `"KV = 890 B/tok"`).
4. **Walkthrough `steps`:** For process explanations, include 3–6 `steps`. Each step specifies `title`, `detail`, `active_nodes` (list of node IDs), and optional `active_edges` (`"source->target"` strings).
5. **Valid references:** Every `edge.source`, `edge.target`, and `step.active_nodes` entry MUST match an exact `node.id`.

## JSON Schema Quick Reference

### `diagram_type: "graph"`
```json
{
  "diagram_id": "mcp-app-flow",
  "title": "MCP App Request Lifecycle",
  "subtitle": "Click any node to inspect or press Play to step through",
  "diagram_type": "graph",
  "direction": "LR",
  "nodes": [
    { "id": "user", "label": "User Prompt", "role": "Input", "group": "Claude Desktop", "detail": "User asks for a visual explanation inside chat." },
    { "id": "llm", "label": "DeepSeek V4.1 Flash", "role": "Model", "group": "Gateway", "detail": "Reads SKILL.md and emits a compact JSON tool call instead of raw HTML.", "formula": "POST /v1/messages" },
    { "id": "mcp", "label": "graph-canvas MCP", "role": "Server", "group": "Local", "detail": "Validates the JSON spec and returns structuredContent bound to ui://graph-canvas/view.html." },
    { "id": "ui", "label": "Inline Iframe", "role": "View", "group": "Claude Desktop", "detail": "Renders interactive SVG nodes, step playback, and Ask-Deeper callbacks." }
  ],
  "edges": [
    { "source": "user", "target": "llm", "label": "messages" },
    { "source": "llm", "target": "mcp", "label": "tool_use JSON" },
    { "source": "mcp", "target": "ui", "label": "structuredContent" }
  ],
  "steps": [
    { "title": "1. Trigger Skill", "detail": "The model detects an explanation task and prepares a structured graph payload.", "active_nodes": ["user", "llm"], "active_edges": ["user->llm"] },
    { "title": "2. Tool Call", "detail": "Compact JSON travels over stdio to the local FastMCP server.", "active_nodes": ["llm", "mcp"], "active_edges": ["llm->mcp"] },
    { "title": "3. Inline Mount", "detail": "Claude Desktop mounts an isolated interactive widget directly inside the message.", "active_nodes": ["mcp", "ui"], "active_edges": ["mcp->ui"] }
  ]
}
```

### `diagram_type: "chart"`
```json
{
  "diagram_id": "kv-cache-compare",
  "title": "KV Cache Size Comparison",
  "subtitle": "Click any bar or point to inspect values",
  "diagram_type": "chart",
  "chart": {
    "kind": "bar",
    "unit": "KB/tok",
    "labels": ["Baseline", "V4 Flash", "V4.1 Flash"],
    "series": [
      { "name": "KV Footprint", "values": [16.0, 3.6, 0.89], "notes": ["Standard MHA cache", "Previous generation compression", "4x smaller HBM footprint"] }
    ]
  }
}
```

## Updating Existing Diagrams
If the user says "add a caching layer to diagram 1" or "highlight the bottleneck in `rag-arch`", call `update_diagram` with that `diagram_id` and the updated fields rather than regenerating unrelated diagrams.

## Fallback
Only if `render_diagram` is unavailable in the current environment, fall back to a concise fenced `mermaid` diagram block.
