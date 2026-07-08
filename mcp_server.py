#!/usr/bin/env python3
"""
quant-log MCP Server

让 Claude / Cursor / 任何支持 MCP 协议的 AI 直接调用 quant-log。

用法 (stdio transport):
    python3 mcp_server.py

在 Claude Desktop 的 claude_desktop_config.json 中添加:
{
  "mcpServers": {
    "quant-log": {
      "command": "python3",
      "args": ["/path/to/quant-log/mcp_server.py"]
    }
  }
}

暴露的工具:
  log_run              记录一次回测
  list_runs            列出所有记录
  get_run              查看单条详情
  compare_runs         对比两条记录
  generate_ai_context  生成结构化 AI 分析上下文
  update_notes         更新备注
  delete_run           删除记录
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.storage import save_run, load_run, list_runs, delete_run, update_notes, KEY_METRICS
from src.compare import compare_runs as _compare_runs
from src.ai_context import generate, _fmt, _METRIC_CN


TOOLS = [
    {
        "name": "log_run",
        "description": "记录一次量化回测结果（指标/参数/代码/备注）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name":           {"type": "string",  "description": "策略名称，如 双均线_v3"},
                "metrics":        {"type": "object",  "description": "回测指标键值对，支持中英文，如 {\"年化收益率\": 0.152, \"夏普比率\": 1.23}"},
                "params":         {"type": "object",  "description": "策略参数，如 {\"ma_short\": 5, \"ma_long\": 20}"},
                "notes":          {"type": "string",  "description": "本次修改说明 / 备注"},
                "platform":       {"type": "string",  "description": "回测平台: joinquant / ricequant / backtrader / other"},
                "backtest_start": {"type": "string",  "description": "回测开始日期，如 2020-01-01"},
                "backtest_end":   {"type": "string",  "description": "回测结束日期，如 2024-12-31"},
                "tags":           {"type": "array",   "items": {"type": "string"}, "description": "标签列表"},
                "code":           {"type": "string",  "description": "策略源代码（可选，AI 分析时更精准）"},
            },
            "required": ["name", "metrics"],
        },
    },
    {
        "name": "list_runs",
        "description": "列出所有回测记录（含核心指标摘要），可按标签筛选",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tag": {"type": "string", "description": "按标签筛选，不传则返回全部"},
            },
        },
    },
    {
        "name": "get_run",
        "description": "获取单条回测记录的完整详情（含代码和所有指标）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "run_id，如 run_090dfce0"},
            },
            "required": ["run_id"],
        },
    },
    {
        "name": "compare_runs",
        "description": "对比两条回测记录，返回每个指标的涨跌方向和变化幅度",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_a": {"type": "string", "description": "基线版本 run_id"},
                "run_b": {"type": "string", "description": "对比版本 run_id"},
            },
            "required": ["run_a", "run_b"],
        },
    },
    {
        "name": "generate_ai_context",
        "description": "生成结构化 AI 分析上下文：策略代码 + 指标 + 版本对比 + 备注，格式化为可直接发给大模型的 prompt",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id":      {"type": "string", "description": "要分析的 run_id"},
                "baseline_id": {"type": "string", "description": "对比基线 run_id（可选）"},
                "question":    {"type": "string", "description": "自定义分析问题（可选）"},
            },
            "required": ["run_id"],
        },
    },
    {
        "name": "update_notes",
        "description": "更新某条回测记录的备注",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
                "notes":  {"type": "string"},
            },
            "required": ["run_id", "notes"],
        },
    },
    {
        "name": "delete_run",
        "description": "删除一条回测记录",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string"},
            },
            "required": ["run_id"],
        },
    },
]


def _run_summary(r):
    m = r.get("metrics", {})
    return {
        "id": r["id"],
        "name": r["name"],
        "created_at": r["created_at"],
        "platform": r.get("platform", ""),
        "backtest_start": r.get("backtest_start", ""),
        "backtest_end": r.get("backtest_end", ""),
        "tags": r.get("tags", []),
        "notes_preview": (r.get("notes") or "")[:80],
        "metrics": {k: m.get(k) for k in KEY_METRICS if m.get(k) is not None},
    }


def call_tool(name, args):
    if name == "log_run":
        run = save_run(
            name=args["name"],
            metrics=args.get("metrics", {}),
            code=args.get("code", ""),
            params=args.get("params", {}),
            notes=args.get("notes", ""),
            platform=args.get("platform", "joinquant"),
            backtest_start=args.get("backtest_start", ""),
            backtest_end=args.get("backtest_end", ""),
            tags=args.get("tags", []),
        )
        return {"ok": True, "run_id": run["id"], "name": run["name"],
                "metrics": run.get("metrics", {})}

    elif name == "list_runs":
        runs = list_runs(tag=args.get("tag"))
        return {"count": len(runs), "runs": [_run_summary(r) for r in runs]}

    elif name == "get_run":
        run = load_run(args["run_id"])
        if not run:
            return {"error": f"run not found: {args['run_id']}"}
        return run

    elif name == "compare_runs":
        ra = load_run(args["run_a"])
        rb = load_run(args["run_b"])
        if not ra:
            return {"error": f"run not found: {args['run_a']}"}
        if not rb:
            return {"error": f"run not found: {args['run_b']}"}
        return _compare_runs(ra, rb)

    elif name == "generate_ai_context":
        run = load_run(args["run_id"])
        if not run:
            return {"error": f"run not found: {args['run_id']}"}
        baseline = load_run(args["baseline_id"]) if args.get("baseline_id") else None
        ctx = generate(run, baseline=baseline, question=args.get("question", ""))
        return {"context": ctx}

    elif name == "update_notes":
        ok = update_notes(args["run_id"], args["notes"])
        return {"ok": ok}

    elif name == "delete_run":
        ok = delete_run(args["run_id"])
        return {"ok": ok}

    else:
        return {"error": f"unknown tool: {name}"}


def handle(req):
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": rid,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "quant-log", "version": "1.0.0"},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}

    if method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments", {})
        try:
            result = call_tool(tool_name, tool_args)
            text = json.dumps(result, ensure_ascii=False, indent=2)
            return {
                "jsonrpc": "2.0", "id": rid,
                "result": {"content": [{"type": "text", "text": text}]},
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0", "id": rid,
                "error": {"code": -32603, "message": str(e)},
            }

    if method in ("notifications/initialized", "notifications/cancelled"):
        return None

    return {
        "jsonrpc": "2.0", "id": rid,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main():
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps({
                "jsonrpc": "2.0", "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }) + "\n")
            sys.stdout.flush()
            continue
        resp = handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
