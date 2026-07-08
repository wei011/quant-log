#!/usr/bin/env python3
"""
quant-log CLI

commands:
  log       记录一次回测结果
  list      列出所有记录
  show      查看单条记录详情
  compare   对比两条记录
  ai        生成 AI 分析上下文（输出到终端，可直接粘给 Claude）
  delete    删除记录
  notes     更新备注
"""
import sys
import os
import json
import argparse

sys.path.insert(0, os.path.dirname(__file__))
from src.storage import save_run, load_run, list_runs, delete_run, update_notes, KEY_METRICS
from src.compare import compare_runs
from src.ai_context import generate, _fmt, _METRIC_CN


def cmd_log(args):
    metrics = {}
    if args.metrics:
        for pair in args.metrics:
            k, _, v = pair.partition("=")
            metrics[k.strip()] = v.strip()

    code = ""
    if args.code and os.path.exists(args.code):
        with open(args.code, encoding="utf-8") as f:
            code = f.read()

    params = {}
    if args.params:
        for pair in args.params:
            k, _, v = pair.partition("=")
            params[k.strip()] = v.strip()

    run = save_run(
        name=args.name,
        metrics=metrics,
        code=code,
        params=params,
        notes=args.notes or "",
        platform=args.platform,
        backtest_start=args.start or "",
        backtest_end=args.end or "",
        tags=args.tags or [],
    )
    print(f"✅ 已记录  id={run['id']}  name={run['name']}")
    _print_metrics(run["metrics"])


def cmd_list(args):
    runs = list_runs(tag=args.tag)
    if not runs:
        print("暂无记录。使用 python3 cli.py log --name 策略名 --metrics 指标=值 来记录第一条。")
        return
    w = max(len(r["name"]) for r in runs)
    header = f"{'ID':<14}  {'名称':<{w}}  {'时间':<19}  {'年化':>8}  {'夏普':>6}  {'最大回撤':>10}  {'胜率':>6}"
    print(header)
    print("-" * len(header))
    for r in runs:
        m = r.get("metrics", {})
        ann = _fmt("annualized_return", m.get("annualized_return"))
        sha = _fmt("sharpe", m.get("sharpe"))
        mdd = _fmt("max_drawdown", m.get("max_drawdown"))
        wr  = _fmt("win_rate", m.get("win_rate"))
        print(f"{r['id']:<14}  {r['name']:<{w}}  {r['created_at'][:19]}  "
              f"{ann:>8}  {sha:>6}  {mdd:>10}  {wr:>6}")


def cmd_show(args):
    run = load_run(args.id)
    if not run:
        print(f"未找到 {args.id}")
        return
    print(f"\n{'='*52}")
    print(f"  {run['name']}  [{run['id']}]")
    print(f"  {run['created_at']}  平台:{run['platform']}")
    if run.get("backtest_start"):
        print(f"  回测区间: {run['backtest_start']} ~ {run['backtest_end']}")
    if run.get("params"):
        print(f"  参数: {run['params']}")
    if run.get("tags"):
        print(f"  标签: {run['tags']}")
    print(f"{'='*52}")
    _print_metrics(run["metrics"])
    if run.get("notes"):
        print(f"\n备注: {run['notes']}")
    if run.get("code") and args.code:
        print(f"\n--- 策略代码 ---\n{run['code']}")


def cmd_compare(args):
    ra = load_run(args.id_a)
    rb = load_run(args.id_b)
    if not ra:
        print(f"未找到 {args.id_a}")
        return
    if not rb:
        print(f"未找到 {args.id_b}")
        return
    cmp = compare_runs(ra, rb)
    print(f"\n对比: [{ra['name']}] vs [{rb['name']}]  →  {cmp['summary']}\n")
    print(f"{'指标':<16}  {ra['name']:>12}  {rb['name']:>12}  {'变化':>12}  {'方向':>4}")
    print("-" * 65)
    for d in cmp["diffs"]:
        cn = _METRIC_CN.get(d["metric"], d["metric"])
        va_s = _fmt(d["metric"], d["a"]) if d["a"] is not None else "N/A"
        vb_s = _fmt(d["metric"], d["b"]) if d["b"] is not None else "N/A"
        if d["diff"] is not None:
            if d["metric"] in {"annualized_return","total_return","max_drawdown",
                               "win_rate","volatility"}:
                diff_s = f"{d['diff']*100:+.2f}pct"
            else:
                diff_s = f"{d['diff']:+.4f}"
            arrow = "↑" if d["better"] else "↓"
        else:
            diff_s, arrow = "—", " "
        print(f"{cn:<16}  {va_s:>12}  {vb_s:>12}  {diff_s:>12}  {arrow:>4}")


def cmd_ai(args):
    run = load_run(args.id)
    if not run:
        print(f"未找到 {args.id}")
        return
    baseline = load_run(args.baseline) if args.baseline else None
    ctx = generate(run, baseline=baseline, question=args.question or "")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(ctx)
        print(f"✅ AI 上下文已写入 {args.out}")
    else:
        print(ctx)
        print("\n" + "─" * 60)
        print("👆 复制以上内容，直接粘给 Claude / ChatGPT 即可开始分析")


def cmd_delete(args):
    ok = delete_run(args.id)
    print("✅ 已删除" if ok else f"未找到 {args.id}")


def cmd_notes(args):
    ok = update_notes(args.id, args.text)
    print("✅ 备注已更新" if ok else f"未找到 {args.id}")


def _print_metrics(m: dict):
    for key in KEY_METRICS:
        val = m.get(key)
        if val is not None:
            cn = _METRIC_CN.get(key, key)
            print(f"  {cn:<12} {_fmt(key, val)}")
    for k, v in m.items():
        if k not in KEY_METRICS:
            print(f"  {k:<12} {v}")


def main():
    p = argparse.ArgumentParser(prog="quant-log", description="量化回测日志 CLI")
    sub = p.add_subparsers(dest="cmd")

    # log
    pl = sub.add_parser("log", help="记录一次回测结果")
    pl.add_argument("--name", required=True)
    pl.add_argument("--metrics", nargs="*", metavar="K=V",
                    help="例: --metrics 年化收益率=0.152 夏普比率=1.23 最大回撤=-0.18")
    pl.add_argument("--code", help="策略代码文件路径")
    pl.add_argument("--params", nargs="*", metavar="K=V")
    pl.add_argument("--notes", default="")
    pl.add_argument("--platform", default="joinquant")
    pl.add_argument("--start", default="")
    pl.add_argument("--end", default="")
    pl.add_argument("--tags", nargs="*")

    # list
    pls = sub.add_parser("list", help="列出所有记录")
    pls.add_argument("--tag", default=None)

    # show
    ps = sub.add_parser("show", help="查看记录详情")
    ps.add_argument("id")
    ps.add_argument("--code", action="store_true")

    # compare
    pc = sub.add_parser("compare", help="对比两条记录")
    pc.add_argument("id_a")
    pc.add_argument("id_b")

    # ai
    pa = sub.add_parser("ai", help="生成 AI 分析上下文")
    pa.add_argument("id")
    pa.add_argument("--baseline", default=None, help="对比的基线 run_id")
    pa.add_argument("--question", default="", help="自定义分析问题")
    pa.add_argument("--out", default=None, help="写入文件路径")

    # delete
    pd = sub.add_parser("delete", help="删除记录")
    pd.add_argument("id")

    # notes
    pn = sub.add_parser("notes", help="更新备注")
    pn.add_argument("id")
    pn.add_argument("text")

    args = p.parse_args()
    dispatch = {
        "log": cmd_log, "list": cmd_list, "show": cmd_show,
        "compare": cmd_compare, "ai": cmd_ai,
        "delete": cmd_delete, "notes": cmd_notes,
    }
    if args.cmd in dispatch:
        dispatch[args.cmd](args)
    else:
        p.print_help()


if __name__ == "__main__":
    main()
