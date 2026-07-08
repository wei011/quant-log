# quant-log · 量化回测日志台

> 记录每次回测 · 版本对比 · 一键生成 AI 分析上下文 · **支持 MCP / HTTP API / CLI 三种调用方式**

做量化的人都有过这个困扰：改了一版代码，回测结果截图完就找不到了；想让 AI 帮分析，得重新粘贴代码、口述背景，数字还对不上。

**quant-log** 解决这三件事：

1. **持久化记录**：每次回测的指标、参数、代码、备注，全部结构化存储在本地
2. **版本对比**：选两条记录，立刻看到每个指标的涨跌方向和幅度
3. **AI 上下文生成**：一键把「策略代码 + 指标 + 版本对比 + 备注」格式化成结构化 prompt，直接粘给 Claude / ChatGPT

---

## 快速开始

```bash
git clone https://github.com/wei011/quant-log
cd quant-log

# 网页版（推荐）
python3 webapp/server.py
# 打开 http://localhost:8089

# 命令行版
python3 cli.py log --name "双均线_v3" \
  --metrics 年化收益率=0.152 夏普比率=1.23 最大回撤=-0.18 胜率=0.54 \
  --params ma_short=5 ma_long=20 \
  --notes "增加了动态止损" \
  --start 2020-01-01 --end 2024-12-31

python3 cli.py list
python3 cli.py compare run_xxxxxxxx run_yyyyyyyy
python3 cli.py ai run_xxxxxxxx --baseline run_yyyyyyyy
```

---

## 接入 AI Agent / Claude / Cursor（MCP 协议）

quant-log 内置 MCP Server，让 Claude 可以**直接调用**，无需人工粘贴结果。

### 配置 Claude Desktop

编辑 `~/Library/Application Support/Claude/claude_desktop_config.json`：

```json
{
  "mcpServers": {
    "quant-log": {
      "command": "python3",
      "args": ["/path/to/quant-log/mcp_server.py"]
    }
  }
}
```

重启 Claude Desktop，就可以对 Claude 说：

> "帮我记录一下今天的双均线策略回测，年化 15.2%，夏普 1.23，最大回撤 -18%"

> "对比一下 run_090dfce0 和 run_dce4bf62，分析哪个版本更好"

> "生成 run_090dfce0 的 AI 分析上下文，和 run_dce4bf62 做对比"

Claude 会自动调用 quant-log 完成操作，并把结果带回对话。

### 暴露的 MCP 工具

| 工具 | 描述 |
|------|------|
| `log_run` | 记录一次回测（指标/参数/代码/备注） |
| `list_runs` | 列出所有记录，可按标签筛选 |
| `get_run` | 获取单条记录完整详情 |
| `compare_runs` | 对比两条记录的逐指标涨跌 |
| `generate_ai_context` | 生成结构化 AI 分析上下文 |
| `update_notes` | 更新备注 |
| `delete_run` | 删除记录 |

---

## HTTP API（供 Agent / 工作流 / n8n / Dify 调用）

启动 webapp 后（`python3 webapp/server.py`，默认端口 8089），暴露 REST API：

```bash
# 列出所有记录
GET /api/runs

# 获取单条详情
GET /api/run?id=run_090dfce0

# 记录回测
POST /api/run
{
  "name": "双均线_v3",
  "metrics": {"年化收益率": 0.152, "夏普比率": 1.23, "最大回撤": -0.18},
  "params": {"ma_short": 5, "ma_long": 20},
  "platform": "joinquant",
  "backtest_start": "2020-01-01",
  "backtest_end": "2024-12-31",
  "notes": "增加了动态止损"
}

# 对比两条记录
GET /api/compare?a=run_xxxxxxxx&b=run_yyyyyyyy

# 生成 AI 上下文
GET /api/ai?id=run_xxxxxxxx&baseline=run_yyyyyyyy
```

在 n8n / Dify / 扣子 / Coze 工作流中：直接用 HTTP Request 节点调用以上接口即可。

---

## 在自定义 Agent 中调用（Python）

```python
import urllib.request, json

BASE = "http://localhost:8089"

def log_run(name, metrics, **kwargs):
    data = json.dumps({"name": name, "metrics": metrics, **kwargs}).encode()
    req = urllib.request.Request(
        f"{BASE}/api/run", data=data,
        headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())

def list_runs():
    with urllib.request.urlopen(f"{BASE}/api/runs") as r:
        return json.loads(r.read())

def get_ai_context(run_id, baseline_id=None):
    url = f"{BASE}/api/ai?id={run_id}"
    if baseline_id:
        url += f"&baseline={baseline_id}"
    with urllib.request.urlopen(url) as r:
        return json.loads(r.read())["context"]

# 使用示例
run = log_run("双均线_v3", {"年化收益率": 0.152, "夏普比率": 1.23})
print(run["run_id"])  # run_xxxxxxxx

ctx = get_ai_context(run["run_id"])
# 把 ctx 发给任何大模型 API 即可
```

---

## 功能对比

| 功能 | CLI | Webapp | MCP | HTTP API |
|------|:---:|:------:|:---:|:--------:|
| 记录回测（指标/参数/代码/备注） | ✅ | ✅ | ✅ | ✅ |
| 列表 & 搜索 | ✅ | ✅ | ✅ | ✅ |
| 版本对比（逐指标涨跌） | ✅ | ✅ | ✅ | ✅ |
| 一键生成 AI 分析上下文 | ✅ | ✅（一键复制） | ✅ | ✅ |
| 备注编辑 | ✅ | ✅ | ✅ | ✅ |

---

## AI 上下文示例

```
# 量化策略回测分析请求

**策略名称**：双均线_v3
**平台**：joinquant
**回测区间**：2020-01-01 至 2024-12-31

## 回测指标
- 年化收益率：15.20%
- 夏普比率：1.2300
- 最大回撤：-18.00%
- 胜率：54.00%

## 与上一版本对比（双均线_v2）
| 指标 | v2 | v3 | 变化 |
|------|----|----|------|
| 年化收益率 | 11.80% | 15.20% | ✅ +3.40pct |
| 夏普比率 | 1.08 | 1.23 | ✅ +0.1500 |
| 最大回撤 | -19.20% | -18.00% | ✅ +1.20pct |

## 本次修改说明
增加了动态止损，MA 周期改为 5/20

## 分析请求
1. 核心指标是否健康？有哪些潜在风险？
2. 与上一版本相比，本次修改是否有效？改善原因是什么？
3. 过拟合风险评估：这份回测结果是否可信？
4. 下一步优化方向建议（具体到参数或逻辑）。
```

---

## 数据存储

所有记录保存在 `~/.quant-log/runs/` 目录，每条记录一个 JSON 文件，可直接用 git 管理、备份、迁移。

## 支持平台

聚宽 / 米筐 / Backtrader / 自研回测框架 / 任意平台（手动填入指标即可）

支持中英文指标名自动识别：`年化收益率` = `annual_return` = `annualized_return`

## License

MIT · Zero dependencies · Python 3.8+
