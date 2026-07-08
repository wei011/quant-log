"""
AI Context Generator
Formats a run (+ optional comparison) into a structured prompt
ready to paste into Claude / ChatGPT / any LLM.
"""
from src.storage import KEY_METRICS
from src.compare import compare_runs


_METRIC_CN = {
    "annualized_return": "年化收益率",
    "total_return": "累计收益率",
    "sharpe": "夏普比率",
    "max_drawdown": "最大回撤",
    "win_rate": "胜率",
    "volatility": "年化波动率",
    "alpha": "Alpha",
    "beta": "Beta",
    "calmar": "Calmar比率",
    "sortino": "Sortino比率",
}


def _fmt(key: str, val) -> str:
    if val is None:
        return "N/A"
    pct_keys = {"annualized_return", "total_return", "max_drawdown",
                "win_rate", "volatility"}
    if key in pct_keys:
        return f"{val*100:.2f}%"
    return f"{val:.4f}"


def generate(run: dict, baseline: dict = None, question: str = "") -> str:
    """
    Generate a structured AI prompt for one run.
    If baseline is provided, includes a version comparison table.
    """
    lines = []

    lines.append("# 量化策略回测分析请求")
    lines.append("")
    lines.append(f"**策略名称**：{run['name']}")
    if run.get("platform"):
        lines.append(f"**平台**：{run['platform']}")
    if run.get("backtest_start") and run.get("backtest_end"):
        lines.append(f"**回测区间**：{run['backtest_start']} 至 {run['backtest_end']}")
    lines.append(f"**记录时间**：{run['created_at']}")
    if run.get("tags"):
        lines.append(f"**标签**：{', '.join(run['tags'])}")
    lines.append("")

    # ── params ────────────────────────────────────────────────────────────────
    if run.get("params"):
        lines.append("## 策略参数")
        for k, v in run["params"].items():
            lines.append(f"- {k} = {v}")
        lines.append("")

    # ── metrics ───────────────────────────────────────────────────────────────
    lines.append("## 回测指标")
    m = run.get("metrics", {})
    for key in KEY_METRICS:
        val = m.get(key)
        if val is not None:
            cn = _METRIC_CN.get(key, key)
            lines.append(f"- {cn}：{_fmt(key, val)}")
    # extra metrics not in KEY_METRICS
    for k, v in m.items():
        if k not in KEY_METRICS:
            lines.append(f"- {k}：{v}")
    lines.append("")

    # ── version comparison ────────────────────────────────────────────────────
    if baseline:
        cmp = compare_runs(baseline, run)
        lines.append(f"## 与上一版本对比（{baseline['name']}）")
        lines.append("")
        lines.append(f"| 指标 | {baseline['name']} | {run['name']} | 变化 |")
        lines.append("|------|------|------|------|")
        for d in cmp["diffs"]:
            key = d["metric"]
            cn = _METRIC_CN.get(key, key)
            va_s = _fmt(key, d["a"]) if d["a"] is not None else "N/A"
            vb_s = _fmt(key, d["b"]) if d["b"] is not None else "N/A"
            if d["diff"] is not None:
                sign = "✅" if d["better"] else "⚠️"
                diff_s = f"{sign} {d['diff']:+.4f}"
                if key in {"annualized_return","total_return","max_drawdown",
                           "win_rate","volatility"}:
                    diff_s = f"{sign} {d['diff']*100:+.2f}pct"
            else:
                diff_s = "—"
            lines.append(f"| {cn} | {va_s} | {vb_s} | {diff_s} |")
        lines.append("")
        lines.append(f"**{cmp['summary']}**")
        lines.append("")

    # ── notes ─────────────────────────────────────────────────────────────────
    if run.get("notes"):
        lines.append("## 本次修改说明")
        lines.append(run["notes"])
        lines.append("")

    # ── code ──────────────────────────────────────────────────────────────────
    if run.get("code"):
        lines.append("## 策略代码")
        lines.append("```python")
        lines.append(run["code"])
        lines.append("```")
        lines.append("")

    # ── questions ─────────────────────────────────────────────────────────────
    lines.append("## 分析请求")
    if question:
        lines.append(question)
    else:
        lines.append("请从以下角度分析：")
        lines.append("1. 核心指标是否健康？有哪些潜在风险？")
        if baseline:
            lines.append("2. 与上一版本相比，本次修改是否有效？改善原因是什么？")
        lines.append("3. 过拟合风险评估：这份回测结果是否可信？")
        lines.append("4. 下一步优化方向建议（具体到参数或逻辑）。")

    return "\n".join(lines)
