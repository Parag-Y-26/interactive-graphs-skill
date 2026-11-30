"""
graph-canvas MCP App Server
Renders multiple inline, Gemini-style interactive diagrams & charts inside Claude Desktop.
Requires: pip install "fastmcp>=3.0.0"
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Literal

from fastmcp import FastMCP
from fastmcp.apps import AppConfig, ResourceCSP
from fastmcp.tools import ToolResult

VIEW_URI = "ui://graph-canvas/view.html"

mcp = FastMCP("graph-canvas")

# Session-scoped store so update_diagram can modify earlier diagrams in the same chat
DIAGRAMS: dict[str, dict[str, Any]] = {}


def _parse_json_arg(value: Any, default: Any) -> Any:
    """Safely parse stringified JSON arguments from gateway/proxy adapters."""
    if value is None:
        return default
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return default
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return default
    return value


def _build_summary(payload: dict[str, Any]) -> str:
    """Short text summary returned to the LLM to minimize KV-cache/context bloat."""
    did = payload["diagram_id"]
    title = payload["title"]
    dtype = payload["diagram_type"]
    if dtype == "chart":
        chart = payload.get("chart") or {}
        n_series = len(chart.get("series") or [])
        n_labels = len(chart.get("labels") or [])
        return (
            f"Rendered interactive chart '{title}' (diagram_id='{did}', "
            f"{n_series} series x {n_labels} points)."
        )
    n_nodes = len(payload.get("nodes") or [])
    n_edges = len(payload.get("edges") or [])
    n_steps = len(payload.get("steps") or [])
    return (
        f"Rendered interactive graph '{title}' (diagram_id='{did}', "
        f"{n_nodes} nodes, {n_edges} edges, {n_steps} walkthrough steps)."
    )


@mcp.tool(app=AppConfig(resource_uri=VIEW_URI))
def render_diagram(
    title: str,
    diagram_type: Literal["graph", "chart"] = "graph",
    subtitle: str = "",
    direction: Literal["LR", "TB"] = "LR",
    nodes: list[dict[str, Any]] | str | None = None,
    edges: list[dict[str, Any]] | str | None = None,
    steps: list[dict[str, Any]] | str | None = None,
    chart: dict[str, Any] | str | None = None,
    diagram_id: str | None = None,
) -> ToolResult:
    """Render an inline interactive diagram or chart inside chat.

    Can be called multiple times in the same response or conversation; each call
    mounts an independent interactive widget.

    Args:
        title: Concise diagram heading.
        diagram_type: "graph" for node-edge/flow/architecture diagrams, or "chart" for bar/line charts.
        subtitle: Optional short caption or user instruction.
        direction: Layout direction for graphs: "LR" (left-to-right) or "TB" (top-to-bottom).
        nodes: Graph nodes: [{id, label, role?, group?, detail?, formula?}].
        edges: Graph edges: [{source, target, label?}].
        steps: Optional step-by-step walkthrough: [{title, detail, active_nodes: [...], active_edges?: ["a->b"]}].
        chart: Chart spec when diagram_type="chart": {kind: "bar"|"line", labels: [...], unit?, series: [{name, values, notes?}]}.
        diagram_id: Optional stable ID for later updates via update_diagram.
    """
    did = (diagram_id or f"diag-{uuid.uuid4().hex[:8]}").strip()
    payload: dict[str, Any] = {
        "diagram_id": did,
        "title": title,
        "subtitle": subtitle,
        "diagram_type": diagram_type,
        "direction": direction if direction in ("LR", "TB") else "LR",
        "nodes": _parse_json_arg(nodes, []),
        "edges": _parse_json_arg(edges, []),
        "steps": _parse_json_arg(steps, []),
        "chart": _parse_json_arg(chart, None),
    }
    DIAGRAMS[did] = payload
    return ToolResult(
        content=_build_summary(payload),
        structured_content=payload,
    )


@mcp.tool(app=AppConfig(resource_uri=VIEW_URI))
def update_diagram(
    diagram_id: str,
    title: str | None = None,
    subtitle: str | None = None,
    direction: Literal["LR", "TB"] | None = None,
    nodes: list[dict[str, Any]] | str | None = None,
    edges: list[dict[str, Any]] | str | None = None,
    steps: list[dict[str, Any]] | str | None = None,
    chart: dict[str, Any] | str | None = None,
) -> ToolResult:
    """Update an existing diagram by diagram_id and render the revised version inline.

    Args:
        diagram_id: The ID of a previously rendered diagram in this session.
        title: Optional replacement title.
        subtitle: Optional replacement subtitle.
        direction: Optional layout direction ("LR" or "TB").
        nodes: Optional replacement nodes list.
        edges: Optional replacement edges list.
        steps: Optional replacement walkthrough steps list.
        chart: Optional replacement chart specification.
    """
    existing = dict(DIAGRAMS.get(diagram_id, {}))
    if not existing:
        existing = {
            "diagram_id": diagram_id,
            "title": title or diagram_id,
            "subtitle": subtitle or "",
            "diagram_type": "chart" if chart is not None else "graph",
            "direction": direction or "LR",
            "nodes": [],
            "edges": [],
            "steps": [],
            "chart": None,
        }

    if title is not None:
        existing["title"] = title
    if subtitle is not None:
        existing["subtitle"] = subtitle
    if direction in ("LR", "TB"):
        existing["direction"] = direction
    if nodes is not None:
        existing["nodes"] = _parse_json_arg(nodes, existing.get("nodes", []))
        existing["diagram_type"] = "graph"
    if edges is not None:
        existing["edges"] = _parse_json_arg(edges, existing.get("edges", []))
    if steps is not None:
        existing["steps"] = _parse_json_arg(steps, existing.get("steps", []))
    if chart is not None:
        existing["chart"] = _parse_json_arg(chart, existing.get("chart"))
        existing["diagram_type"] = "chart"

    DIAGRAMS[diagram_id] = existing
    return ToolResult(
        content=_build_summary(existing),
        structured_content=existing,
    )


VIEW_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Interactive Graph Canvas</title>
<style>
  :root {
    --bg: #ffffff;
    --surface: #f7f7f8;
    --surface-2: #efefef;
    --border: #e2e2e6;
    --border-strong: #c8c8cf;
    --text: #111114;
    --muted: #666670;
    --accent: #111114;
    --accent-soft: rgba(17, 17, 20, 0.08);
    --highlight: #2563eb;
    --highlight-soft: rgba(37, 99, 235, 0.12);
    --node-fill: #ffffff;
    --edge: #9ca3af;
    --group-bg: rgba(17, 17, 20, 0.03);
    --shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
  }
  [data-theme="dark"] {
    --bg: #141416;
    --surface: #1c1c20;
    --surface-2: #26262c;
    --border: #2e2e36;
    --border-strong: #454550;
    --text: #f3f3f6;
    --muted: #9898a6;
    --accent: #f3f3f6;
    --accent-soft: rgba(243, 243, 246, 0.1);
    --highlight: #60a5fa;
    --highlight-soft: rgba(96, 165, 250, 0.16);
    --node-fill: #1c1c20;
    --edge: #686878;
    --group-bg: rgba(255, 255, 255, 0.03);
    --shadow: 0 2px 10px rgba(0, 0, 0, 0.35);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    overflow: hidden;
    user-select: none;
  }
  .shell {
    display: flex;
    flex-direction: column;
    height: 520px;
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
    background: var(--bg);
  }
  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 14px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
  }
  .title-wrap { min-width: 0; }
  .title {
    font-size: 14px;
    font-weight: 600;
    letter-spacing: -0.01em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .subtitle {
    font-size: 11.5px;
    color: var(--muted);
    margin-top: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .controls {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }
  button {
    font: inherit;
    font-size: 11.5px;
    font-weight: 500;
    padding: 5px 9px;
    border-radius: 7px;
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text);
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s;
  }
  button:hover { background: var(--surface-2); border-color: var(--border-strong); }
  button.primary {
    background: var(--accent);
    color: var(--bg);
    border-color: var(--accent);
  }
  button.primary:hover { opacity: 0.88; }
  .stage {
    position: relative;
    flex: 1;
    overflow: hidden;
    cursor: grab;
    background-image: radial-gradient(var(--border) 1px, transparent 1px);
    background-size: 18px 18px;
  }
  .stage:active { cursor: grabbing; }
  svg { width: 100%; height: 100%; display: block; }
  .node-card { cursor: pointer; transition: opacity 0.2s; }
  .node-card rect {
    fill: var(--node-fill);
    stroke: var(--border-strong);
    stroke-width: 1.4;
    rx: 10;
    ry: 10;
    filter: drop-shadow(0 2px 5px rgba(0, 0, 0, 0.06));
    transition: stroke 0.18s, stroke-width 0.18s, fill 0.18s;
  }
  .node-card:hover rect { stroke: var(--accent); stroke-width: 1.8; }
  .node-card.selected rect,
  .node-card.active rect {
    stroke: var(--highlight);
    stroke-width: 2.4;
    fill: var(--highlight-soft);
  }
  .node-card.dimmed { opacity: 0.3; }
  .node-label { font-size: 12.5px; font-weight: 600; fill: var(--text); }
  .node-role { font-size: 10px; font-weight: 500; fill: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .edge-path {
    fill: none;
    stroke: var(--edge);
    stroke-width: 1.6;
    transition: stroke 0.2s, stroke-width 0.2s, opacity 0.2s;
  }
  .edge-path.active {
    stroke: var(--highlight);
    stroke-width: 2.5;
    stroke-dasharray: 6 4;
    animation: flow 0.8s linear infinite;
  }
  .edge-path.dimmed { opacity: 0.22; }
  @keyframes flow { to { stroke-dashoffset: -20; } }
  .edge-label-bg { fill: var(--bg); stroke: var(--border); stroke-width: 1; rx: 4; }
  .edge-label { font-size: 10.5px; fill: var(--muted); font-weight: 500; }
  .group-rect {
    fill: var(--group-bg);
    stroke: var(--border-strong);
    stroke-width: 1;
    stroke-dasharray: 4 4;
    rx: 12;
  }
  .group-label { font-size: 10.5px; font-weight: 600; fill: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
  .bottom-panel {
    border-top: 1px solid var(--border);
    background: var(--surface);
    padding: 10px 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .inspector {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
  }
  .insp-body { flex: 1; min-width: 0; }
  .insp-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .insp-title { font-size: 13px; font-weight: 600; }
  .badge {
    font-size: 10px;
    padding: 2px 6px;
    border-radius: 99px;
    background: var(--accent-soft);
    color: var(--text);
    font-weight: 600;
  }
  .formula {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 11px;
    padding: 2px 6px;
    border-radius: 5px;
    background: var(--surface-2);
    color: var(--highlight);
  }
  .insp-detail {
    font-size: 12px;
    line-height: 1.45;
    color: var(--muted);
    margin-top: 4px;
  }
  .stepper {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding-top: 8px;
    border-top: 1px solid var(--border);
  }
  .stepper-controls { display: flex; align-items: center; gap: 6px; }
  .step-dots { display: flex; gap: 5px; align-items: center; }
  .dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: var(--border-strong); cursor: pointer;
  }
  .dot.active { background: var(--highlight); width: 18px; border-radius: 99px; }
  .step-counter { font-size: 11px; color: var(--muted); font-variant-numeric: tabular-nums; }
  .empty {
    position: absolute; inset: 0; display: grid; place-items: center;
    color: var(--muted); font-size: 13px;
  }
</style>
</head>
<body>
<div class="shell" id="shell">
  <div class="topbar">
    <div class="title-wrap">
      <div class="title" id="title">Waiting for diagram...</div>
      <div class="subtitle" id="subtitle"></div>
    </div>
    <div class="controls" id="controls">
      <button id="btn-dir" title="Flip layout direction">Flip LR/TB</button>
      <button id="btn-fit" title="Reset zoom and pan">Fit</button>
      <button id="btn-export" title="Download SVG">SVG</button>
    </div>
  </div>
  <div class="stage" id="stage">
    <div class="empty" id="empty">Rendering interactive diagram...</div>
    <svg id="svg" xmlns="http://www.w3.org/2000/svg"></svg>
  </div>
  <div class="bottom-panel" id="bottom-panel">
    <div class="inspector">
      <div class="insp-body">
        <div class="insp-head">
          <span class="insp-title" id="insp-title">Click any element to inspect</span>
          <span class="badge" id="insp-role" style="display:none"></span>
          <span class="formula" id="insp-formula" style="display:none"></span>
        </div>
        <div class="insp-detail" id="insp-detail">Pan by dragging, scroll to zoom, or click nodes to inspect details and ask follow-up questions.</div>
      </div>
      <button class="primary" id="btn-ask" style="display:none">Ask deeper</button>
    </div>
    <div class="stepper" id="stepper" style="display:none">
      <div class="stepper-controls">
        <button id="btn-prev">Prev</button>
        <button id="btn-play" class="primary">Play</button>
        <button id="btn-next">Next</button>
        <button id="btn-clear-step">All</button>
      </div>
      <div class="step-dots" id="step-dots"></div>
      <div class="step-counter" id="step-counter"></div>
    </div>
  </div>
</div>

<script type="module">
import { App } from "https://unpkg.com/@modelcontextprotocol/ext-apps@2.0.3/app-with-deps";

const app = new App({ name: "graph-canvas", version: "1.0.0" }, {}, { autoResize: true });

let spec = null;
let selectedId = null;
let activeStep = -1;
let playTimer = null;
let viewBox = { x: 0, y: 0, w: 800, h: 420 };
let baseViewBox = { x: 0, y: 0, w: 800, h: 420 };
let dragging = false;
let dragStart = { x: 0, y: 0 };

const $ = (id) => document.getElementById(id);
const svg = $("svg");
const NS = "http://www.w3.org/2000/svg";

function el(tag, attrs = {}, text = null) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (text !== null) node.textContent = text;
  return node;
}

function applyTheme(ctx) {
  const theme = ctx?.theme || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  document.documentElement.setAttribute("data-theme", theme === "dark" ? "dark" : "light");
}

function setViewBox(vb) {
  viewBox = { ...vb };
  svg.setAttribute("viewBox", `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
}

function stopPlayback() {
  if (playTimer) { clearInterval(playTimer); playTimer = null; }
  $("btn-play").textContent = "Play";
}

function setInspector({ title, role = "", formula = "", detail = "", askPrompt = "" }) {
  $("insp-title").textContent = title || "Overview";
  const r = $("insp-role");
  r.style.display = role ? "inline-block" : "none";
  r.textContent = role;
  const f = $("insp-formula");
  f.style.display = formula ? "inline-block" : "none";
  f.textContent = formula;
  $("insp-detail").textContent = detail || "";
  const ask = $("btn-ask");
  if (askPrompt) {
    ask.style.display = "inline-block";
    ask.onclick = async () => {
      try {
        await app.sendMessage({ role: "user", content: [{ type: "text", text: askPrompt }] });
      } catch (err) {
        console.error("sendMessage failed:", err);
      }
    };
  } else {
    ask.style.display = "none";
  }
}

/* ---------- Layered Graph Layout (Topological, Cycle-Safe) ---------- */
function computeGraphLayout(nodes, edges, direction) {
  const nodeMap = new Map(nodes.map((n) => [n.id, n]));
  const indeg = new Map(nodes.map((n) => [n.id, 0]));
  const adj = new Map(nodes.map((n) => [n.id, []]));

  for (const e of edges) {
    if (nodeMap.has(e.source) && nodeMap.has(e.target) && e.source !== e.target) {
      adj.get(e.source).push(e.target);
      indeg.set(e.target, (indeg.get(e.target) || 0) + 1);
    }
  }

  const rank = new Map();
  const queue = [];
  for (const [id, d] of indeg.entries()) {
    if (d === 0) { queue.push(id); rank.set(id, 0); }
  }
  if (queue.length === 0 && nodes.length > 0) {
    queue.push(nodes[0].id);
    rank.set(nodes[0].id, 0);
  }

  const visited = new Set();
  while (queue.length > 0) {
    const u = queue.shift();
    if (visited.has(u)) continue;
    visited.add(u);
    const ru = rank.get(u) ?? 0;
    for (const v of adj.get(u) || []) {
      if (!visited.has(v)) {
        rank.set(v, Math.max(rank.get(v) ?? 0, ru + 1));
        indeg.set(v, (indeg.get(v) || 1) - 1);
        if (indeg.get(v) <= 0) queue.push(v);
      }
    }
  }
  for (const n of nodes) {
    if (!rank.has(n.id)) rank.set(n.id, 0);
  }

  const layers = new Map();
  for (const n of nodes) {
    const r = rank.get(n.id);
    if (!layers.has(r)) layers.set(r, []);
    layers.get(r).push(n);
  }

  const nodeW = 168;
  const nodeH = 62;
  const gapMain = direction === "LR" ? 230 : 122;
  const gapCross = direction === "LR" ? 96 : 204;

  const pos = new Map();
  const sortedRanks = [...layers.keys()].sort((a, b) => a - b);
  let maxCross = 0;
  for (const r of sortedRanks) maxCross = Math.max(maxCross, layers.get(r).length);

  for (const r of sortedRanks) {
    const list = layers.get(r);
    const offset = ((maxCross - list.length) * gapCross) / 2;
    list.forEach((n, idx) => {
      const mainCoord = 48 + r * gapMain;
      const crossCoord = 48 + offset + idx * gapCross;
      const x = direction === "LR" ? mainCoord : crossCoord;
      const y = direction === "LR" ? crossCoord : mainCoord;
      pos.set(n.id, { x, y, w: nodeW, h: nodeH, cx: x + nodeW / 2, cy: y + nodeH / 2 });
    });
  }

  return pos;
}

function renderGraph() {
  svg.innerHTML = "";
  const nodes = spec.nodes || [];
  const edges = spec.edges || [];
  const dir = spec.direction || "LR";
  const pos = computeGraphLayout(nodes, edges, dir);

  const defs = el("defs");
  const mk = (id, color) => {
    const m = el("marker", { id, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 6, markerHeight: 6, orient: "auto-start-reverse" });
    m.appendChild(el("path", { d: "M 0 1 L 10 5 L 0 9 z", fill: color }));
    return m;
  };
  defs.appendChild(mk("arrow", "var(--edge)"));
  defs.appendChild(mk("arrow-active", "var(--highlight)"));
  svg.appendChild(defs);

  const root = el("g", { id: "scene" });
  svg.appendChild(root);

  // Groups
  const groups = new Map();
  for (const n of nodes) {
    if (!n.group) continue;
    if (!groups.has(n.group)) groups.set(n.group, []);
    groups.get(n.group).push(pos.get(n.id));
  }
  for (const [gname, boxes] of groups.entries()) {
    const pad = 16;
    const minX = Math.min(...boxes.map((b) => b.x)) - pad;
    const minY = Math.min(...boxes.map((b) => b.y)) - pad - 14;
    const maxX = Math.max(...boxes.map((b) => b.x + b.w)) + pad;
    const maxY = Math.max(...boxes.map((b) => b.y + b.h)) + pad;
    root.appendChild(el("rect", { class: "group-rect", x: minX, y: minY, width: maxX - minX, height: maxY - minY }));
    root.appendChild(el("text", { class: "group-label", x: minX + 10, y: minY + 14 }, gname));
  }

  // Highlight state
  const stepObj = activeStep >= 0 && spec.steps?.[activeStep] ? spec.steps[activeStep] : null;
  const activeNodeSet = new Set(stepObj?.active_nodes || []);
  const activeEdgeSet = new Set(stepObj?.active_edges || []);

  // Edges
  for (const e of edges) {
    const a = pos.get(e.source);
    const b = pos.get(e.target);
    if (!a || !b) continue;

    let x1, y1, x2, y2, d;
    if (dir === "LR") {
      x1 = a.x + a.w; y1 = a.cy;
      x2 = b.x - 2; y2 = b.cy;
      const dx = Math.max(40, Math.abs(x2 - x1) * 0.45);
      d = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
    } else {
      x1 = a.cx; y1 = a.y + a.h;
      x2 = b.cx; y2 = b.y - 2;
      const dy = Math.max(30, Math.abs(y2 - y1) * 0.45);
      d = `M ${x1} ${y1} C ${x1} ${y1 + dy}, ${x2} ${y2 - dy}, ${x2} ${y2}`;
    }

    const key = `${e.source}->${e.target}`;
    const isStepActive = stepObj && (activeEdgeSet.has(key) || (activeNodeSet.has(e.source) && activeNodeSet.has(e.target)));
    const isSelActive = selectedId && (e.source === selectedId || e.target === selectedId);
    const isActive = isStepActive || isSelActive;
    const isDimmed = (stepObj || selectedId) && !isActive;

    const cls = `edge-path${isActive ? " active" : ""}${isDimmed ? " dimmed" : ""}`;
    root.appendChild(el("path", { class: cls, d, "marker-end": isActive ? "url(#arrow-active)" : "url(#arrow)" }));

    if (e.label) {
      const mx = (x1 + x2) / 2;
      const my = (y1 + y2) / 2;
      const tw = Math.min(120, e.label.length * 6.2 + 12);
      const lg = el("g", { opacity: isDimmed ? 0.3 : 1 });
      lg.appendChild(el("rect", { class: "edge-label-bg", x: mx - tw / 2, y: my - 9, width: tw, height: 18 }));
      lg.appendChild(el("text", { class: "edge-label", x: mx, y: my + 3.5, "text-anchor": "middle" }, e.label));
      root.appendChild(lg);
    }
  }

  // Nodes
  for (const n of nodes) {
    const p = pos.get(n.id);
    if (!p) continue;
    const isSel = selectedId === n.id;
    const isStep = stepObj && activeNodeSet.has(n.id);
    const isNeighbor = selectedId && edges.some((e) => (e.source === selectedId && e.target === n.id) || (e.target === selectedId && e.source === n.id));
    const isDimmed = (stepObj && !isStep) || (selectedId && !isSel && !isNeighbor);

    const g = el("g", {
      class: `node-card${isSel ? " selected" : ""}${isStep ? " active" : ""}${isDimmed ? " dimmed" : ""}`,
      transform: `translate(${p.x}, ${p.y})`,
    });
    g.appendChild(el("rect", { width: p.w, height: p.h }));

    if (n.role) {
      g.appendChild(el("text", { class: "node-role", x: 12, y: 20 }, n.role.slice(0, 22)));
    }
    const labelText = n.label.length > 21 ? n.label.slice(0, 20) + "…" : n.label;
    g.appendChild(el("text", { class: "node-label", x: 12, y: n.role ? 41 : 36 }, labelText));

    g.onclick = (ev) => {
      ev.stopPropagation();
      stopPlayback();
      activeStep = -1;
      selectedId = selectedId === n.id ? null : n.id;
      if (selectedId) {
        setInspector({
          title: n.label,
          role: n.role || n.group || "",
          formula: n.formula || "",
          detail: n.detail || "No additional detail provided.",
          askPrompt: `Explain the "${n.label}" component from the "${spec.title}" diagram in more depth, including edge cases and internals.`,
        });
      } else {
        setInspector({
          title: spec.title,
          detail: spec.subtitle || "Click any node to inspect details.",
        });
      }
      renderGraph();
      renderStepper();
    };
    root.appendChild(g);
  }

  // Fit bounds
  const xs = [...pos.values()].flatMap((p) => [p.x - 36, p.x + p.w + 36]);
  const ys = [...pos.values()].flatMap((p) => [p.y - 42, p.y + p.h + 36]);
  if (xs.length) {
    const minX = Math.min(...xs), maxX = Math.max(...xs);
    const minY = Math.min(...ys), maxY = Math.max(...ys);
    baseViewBox = { x: minX, y: minY, w: Math.max(460, maxX - minX), h: Math.max(260, maxY - minY) };
    setViewBox(baseViewBox);
  }
}

/* ---------- Interactive Bar / Line Chart Renderer ---------- */
function renderChart() {
  svg.innerHTML = "";
  const chart = spec.chart || {};
  const labels = chart.labels || [];
  const series = chart.series || [];
  const kind = chart.kind === "line" ? "line" : "bar";
  const unit = chart.unit ? ` ${chart.unit}` : "";

  const W = 760, H = 340;
  const pad = { top: 38, right: 32, bottom: 52, left: 60 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const allVals = series.flatMap((s) => s.values || []);
  const maxVal = Math.max(1, ...allVals) * 1.15;
  const palette = ["#2563eb", "#10b981", "#f59e0b", "#8b5cf6", "#ef4444"];

  baseViewBox = { x: 0, y: 0, w: W, h: H };
  setViewBox(baseViewBox);

  // Gridlines & Y axis
  for (let i = 0; i <= 4; i++) {
    const frac = i / 4;
    const y = pad.top + plotH - frac * plotH;
    const val = (maxVal * frac).toFixed(maxVal >= 10 ? 0 : 2);
    svg.appendChild(el("line", { x1: pad.left, y1: y, x2: W - pad.right, y2: y, stroke: "var(--border)", "stroke-dasharray": "3 3" }));
    svg.appendChild(el("text", { x: pad.left - 8, y: y + 4, "text-anchor": "end", class: "edge-label" }, `${val}${unit}`));
  }

  // Legend
  series.forEach((s, si) => {
    const lx = pad.left + si * 140;
    svg.appendChild(el("rect", { x: lx, y: 12, width: 10, height: 10, rx: 2, fill: palette[si % palette.length] }));
    svg.appendChild(el("text", { x: lx + 16, y: 21, class: "edge-label" }, s.name || `Series ${si + 1}`));
  });

  const stepX = plotW / Math.max(1, labels.length);
  labels.forEach((lbl, li) => {
    const cx = pad.left + stepX * (li + 0.5);
    svg.appendChild(el("text", { x: cx, y: H - 22, "text-anchor": "middle", class: "edge-label" }, String(lbl)));
  });

  if (kind === "bar") {
    const groupW = stepX * 0.68;
    const barW = groupW / Math.max(1, series.length);
    series.forEach((s, si) => {
      const color = palette[si % palette.length];
      (s.values || []).forEach((v, li) => {
        const bh = (Math.max(0, v) / maxVal) * plotH;
        const bx = pad.left + stepX * (li + 0.5) - groupW / 2 + si * barW;
        const by = pad.top + plotH - bh;
        const rect = el("rect", { x: bx + 2, y: by, width: Math.max(6, barW - 4), height: bh, rx: 4, fill: color, opacity: 0.88, style: "cursor:pointer" });
        rect.onclick = () => {
          const note = s.notes?.[li] || `${s.name} at ${labels[li]} is ${v}${unit}.`;
          setInspector({
            title: `${labels[li]} — ${s.name}`,
            formula: `${v}${unit}`,
            detail: note,
            askPrompt: `Explain why ${s.name} has value ${v}${unit} for "${labels[li]}" in the "${spec.title}" chart.`,
          });
        };
        svg.appendChild(rect);
      });
    });
  } else {
    series.forEach((s, si) => {
      const color = palette[si % palette.length];
      const pts = (s.values || []).map((v, li) => ({
        x: pad.left + stepX * (li + 0.5),
        y: pad.top + plotH - (Math.max(0, v) / maxVal) * plotH,
        v,
        li,
      }));
      if (pts.length > 1) {
        const d = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x} ${p.y}`).join(" ");
        svg.appendChild(el("path", { d, fill: "none", stroke: color, "stroke-width": 2.4 }));
      }
      pts.forEach((p) => {
        const c = el("circle", { cx: p.x, cy: p.y, r: 5.5, fill: color, stroke: "var(--bg)", "stroke-width": 2, style: "cursor:pointer" });
        c.onclick = () => {
          const note = s.notes?.[p.li] || `${s.name} at ${labels[p.li]} is ${p.v}${unit}.`;
          setInspector({
            title: `${labels[p.li]} — ${s.name}`,
            formula: `${p.v}${unit}`,
            detail: note,
            askPrompt: `Explain the data point ${labels[p.li]} (${p.v}${unit}) for ${s.name} in "${spec.title}".`,
          });
        };
        svg.appendChild(c);
      });
    });
  }
}

/* ---------- Walkthrough Stepper ---------- */
function goToStep(idx) {
  const steps = spec?.steps || [];
  if (!steps.length) return;
  selectedId = null;
  activeStep = idx;
  if (idx >= 0 && idx < steps.length) {
    const st = steps[idx];
    setInspector({
      title: st.title || `Step ${idx + 1}`,
      role: `Step ${idx + 1} / ${steps.length}`,
      detail: st.detail || "",
      askPrompt: `Walk me through "${st.title}" from "${spec.title}" with a concrete example.`,
    });
  } else {
    setInspector({ title: spec.title, detail: spec.subtitle || "Showing full diagram." });
  }
  renderGraph();
  renderStepper();
}

function renderStepper() {
  const steps = spec?.steps || [];
  const bar = $("stepper");
  if (spec?.diagram_type !== "graph" || !steps.length) {
    bar.style.display = "none";
    return;
  }
  bar.style.display = "flex";
  const dots = $("step-dots");
  dots.innerHTML = "";
  steps.forEach((_, i) => {
    const d = document.createElement("div");
    d.className = `dot${activeStep === i ? " active" : ""}`;
    d.onclick = () => { stopPlayback(); goToStep(i); };
    dots.appendChild(d);
  });
  $("step-counter").textContent = activeStep >= 0 ? `${activeStep + 1} / ${steps.length}` : `All (${steps.length} steps)`;
}

function loadSpec(data) {
  spec = data;
  selectedId = null;
  activeStep = -1;
  stopPlayback();
  $("empty").style.display = "none";
  $("title").textContent = spec.title || "Interactive Diagram";
  $("subtitle").textContent = spec.subtitle || "";
  $("btn-dir").style.display = spec.diagram_type === "graph" ? "inline-block" : "none";

  setInspector({
    title: spec.title || "Overview",
    detail: spec.subtitle || (spec.diagram_type === "chart" ? "Click any bar or data point to inspect." : "Click any node to inspect, or press Play to step through."),
  });

  if (spec.diagram_type === "chart") {
    renderChart();
  } else {
    renderGraph();
  }
  renderStepper();
}

/* ---------- Controls & Pan/Zoom ---------- */
$("btn-dir").onclick = () => {
  if (!spec || spec.diagram_type !== "graph") return;
  spec.direction = spec.direction === "LR" ? "TB" : "LR";
  renderGraph();
};
$("btn-fit").onclick = () => setViewBox(baseViewBox);
$("btn-export").onclick = () => {
  const blob = new Blob([svg.outerHTML], { type: "image/svg+xml" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${(spec?.diagram_id || "diagram")}.svg`;
  a.click();
};
$("btn-prev").onclick = () => {
  stopPlayback();
  const len = spec?.steps?.length || 0;
  if (len) goToStep(activeStep <= 0 ? len - 1 : activeStep - 1);
};
$("btn-next").onclick = () => {
  stopPlayback();
  const len = spec?.steps?.length || 0;
  if (len) goToStep((activeStep + 1) % len);
};
$("btn-clear-step").onclick = () => { stopPlayback(); goToStep(-1); };
$("btn-play").onclick = () => {
  const len = spec?.steps?.length || 0;
  if (!len) return;
  if (playTimer) { stopPlayback(); return; }
  $("btn-play").textContent = "Pause";
  goToStep(activeStep < 0 ? 0 : (activeStep + 1) % len);
  playTimer = setInterval(() => {
    goToStep((activeStep + 1) % len);
  }, 2200);
};

const stage = $("stage");
stage.addEventListener("wheel", (e) => {
  e.preventDefault();
  const factor = e.deltaY > 0 ? 1.1 : 0.9;
  const nw = viewBox.w * factor;
  const nh = viewBox.h * factor;
  setViewBox({
    x: viewBox.x + (viewBox.w - nw) / 2,
    y: viewBox.y + (viewBox.h - nh) / 2,
    w: nw,
    h: nh,
  });
}, { passive: false });

stage.addEventListener("mousedown", (e) => {
  dragging = true;
  dragStart = { x: e.clientX, y: e.clientY };
});
window.addEventListener("mousemove", (e) => {
  if (!dragging) return;
  const rect = svg.getBoundingClientRect();
  const dx = ((e.clientX - dragStart.x) / Math.max(1, rect.width)) * viewBox.w;
  const dy = ((e.clientY - dragStart.y) / Math.max(1, rect.height)) * viewBox.h;
  dragStart = { x: e.clientX, y: e.clientY };
  setViewBox({ x: viewBox.x - dx, y: viewBox.y - dy, w: viewBox.w, h: viewBox.h });
});
window.addEventListener("mouseup", () => { dragging = false; });

/* ---------- MCP Apps Bridge ---------- */
app.ontoolresult = (result) => {
  let payload = result?.structuredContent;
  if (!payload && Array.isArray(result?.content)) {
    const txt = result.content.find((c) => c.type === "text")?.text;
    if (txt) {
      try { payload = JSON.parse(txt); } catch (_) {}
    }
  }
  if (payload) loadSpec(payload);
};

app.onhostcontextchanged = (ctx) => applyTheme(ctx);

await app.connect();
applyTheme(app.getHostContext());
</script>
</body>
</html>
"""


@mcp.resource(
    VIEW_URI,
    app=AppConfig(csp=ResourceCSP(resource_domains=["https://unpkg.com"])),
)
def graph_canvas_view() -> str:
    """Interactive SVG graph and chart renderer for MCP Apps."""
    return VIEW_HTML


if __name__ == "__main__":
    mcp.run(transport="stdio")
