import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

from src.storage import list_runs, load_run, save_run, delete_run, update_notes, KEY_METRICS
from src.compare import compare_runs
from src.ai_context import generate, _fmt

PORT = 8089


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send_json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, html):
        body = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def read_body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n)) if n else {}

    def do_GET(self):
        p = urlparse(self.path)
        qs = parse_qs(p.query)
        q = lambda k, d=None: (qs.get(k, [d])[0])

        if p.path == "/":
            self.send_html(HTML)
        elif p.path == "/api/runs":
            runs = list_runs(tag=q("tag"))
            self.send_json([_run_summary(r) for r in runs])
        elif p.path == "/api/run":
            run = load_run(q("id", ""))
            self.send_json(run or {"error": "not found"}, 200 if run else 404)
        elif p.path == "/api/compare":
            ra, rb = load_run(q("a", "")), load_run(q("b", ""))
            if not ra or not rb:
                self.send_json({"error": "run not found"}, 404); return
            self.send_json(compare_runs(ra, rb))
        elif p.path == "/api/ai":
            run = load_run(q("id", ""))
            if not run:
                self.send_json({"error": "not found"}, 404); return
            baseline = load_run(q("baseline", "")) if q("baseline") else None
            ctx = generate(run, baseline=baseline)
            self.send_json({"context": ctx})
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        p = urlparse(self.path)
        body = self.read_body()

        if p.path == "/api/run":
            required = {"name", "metrics"}
            if not required.issubset(body):
                self.send_json({"error": f"missing fields: {required - body.keys()}"}, 400); return
            run = save_run(
                name=body["name"],
                metrics=body.get("metrics", {}),
                code=body.get("code", ""),
                params=body.get("params", {}),
                notes=body.get("notes", ""),
                platform=body.get("platform", "joinquant"),
                backtest_start=body.get("backtest_start", ""),
                backtest_end=body.get("backtest_end", ""),
                tags=body.get("tags", []),
            )
            self.send_json(run)
        elif p.path == "/api/notes":
            ok = update_notes(body.get("id", ""), body.get("notes", ""))
            self.send_json({"ok": ok})
        else:
            self.send_json({"error": "not found"}, 404)

    def do_DELETE(self):
        p = urlparse(self.path)
        qs = parse_qs(p.query)
        run_id = (qs.get("id", [""])[0])
        ok = delete_run(run_id)
        self.send_json({"ok": ok})


def _run_summary(r):
    m = r.get("metrics", {})
    return {
        "id": r["id"], "name": r["name"],
        "created_at": r["created_at"], "platform": r.get("platform", ""),
        "backtest_start": r.get("backtest_start", ""),
        "backtest_end": r.get("backtest_end", ""),
        "tags": r.get("tags", []),
        "notes_preview": (r.get("notes") or "")[:60],
        "metrics": {k: m.get(k) for k in KEY_METRICS if m.get(k) is not None},
    }


# ── HTML ──────────────────────────────────────────────────────────────────────
HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>quant-log · 量化回测日志台</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'PingFang SC','Microsoft YaHei',sans-serif;background:#0d1117;color:#e6edf3;min-height:100vh}
.hdr{background:#161b22;border-bottom:1px solid #21262d;padding:16px 24px;display:flex;align-items:center;gap:16px}
.hdr h1{font-size:18px;font-weight:800;color:#fff}.hdr h1 span{color:#58a6ff}
.hdr .sub{font-size:12px;color:#8b949e}
.wrap{max-width:1100px;margin:0 auto;padding:20px 16px}
.toolbar{display:flex;gap:10px;margin-bottom:16px;flex-wrap:wrap;align-items:center}
.btn{background:#21262d;border:1px solid #30363d;color:#e6edf3;padding:7px 14px;border-radius:6px;font-size:13px;cursor:pointer}
.btn:hover{background:#30363d}.btn.primary{background:#1f6feb;border-color:#1f6feb;color:#fff}
.btn.primary:hover{background:#388bfd}.btn.danger{background:rgba(239,68,68,.15);border-color:rgba(239,68,68,.4);color:#f87171}
.btn.green{background:rgba(86,211,100,.15);border-color:rgba(86,211,100,.4);color:#56d364}
input,select,textarea{background:#0d1117;border:1px solid #30363d;color:#e6edf3;padding:7px 10px;border-radius:6px;font-size:13px;width:100%}
input:focus,select:focus,textarea:focus{outline:none;border-color:#58a6ff}
.grid{display:grid;grid-template-columns:340px 1fr;gap:16px;align-items:start}
.card{background:#161b22;border:1px solid #21262d;border-radius:10px;padding:16px}
.card-title{font-size:11px;letter-spacing:1.5px;color:#8b949e;text-transform:uppercase;margin-bottom:12px}
.run-row{display:flex;align-items:center;gap:8px;padding:10px 12px;border-radius:8px;cursor:pointer;border:1px solid transparent;margin-bottom:6px}
.run-row:hover{background:#21262d}.run-row.active{background:#0d419d22;border-color:#1f6feb}
.run-row.selected-b{background:#0a3d0a;border-color:#56d364}
.run-name{font-size:14px;font-weight:600;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.run-meta{font-size:11px;color:#8b949e}
.badge{font-size:10px;padding:2px 6px;border-radius:4px;background:#21262d;color:#8b949e}
.metric-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px}
.m-card{background:#0d1117;border-radius:8px;padding:10px 12px}
.m-name{font-size:10px;color:#8b949e;margin-bottom:3px}
.m-val{font-size:20px;font-weight:800}
.tabs{display:flex;gap:0;border-bottom:1px solid #21262d;margin-bottom:16px}
.tab{padding:8px 16px;font-size:13px;cursor:pointer;border-bottom:2px solid transparent;color:#8b949e}
.tab.active{color:#58a6ff;border-bottom-color:#58a6ff}
.tab-pane{display:none}.tab-pane.active{display:block}
.diff-table{width:100%;border-collapse:collapse;font-size:13px}
.diff-table th,.diff-table td{padding:8px 10px;border:1px solid #21262d;text-align:left}
.diff-table th{background:#161b22;color:#8b949e;font-weight:600}
.up{color:#56d364}.down{color:#f85149}.neutral{color:#8b949e}
.ai-box{background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:14px;font-family:monospace;font-size:12px;line-height:1.7;white-space:pre-wrap;max-height:480px;overflow-y:auto;color:#cdd9e5}
.form-group{margin-bottom:12px}
.form-group label{font-size:12px;color:#8b949e;display:block;margin-bottom:4px}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.toast{position:fixed;bottom:24px;right:24px;background:#161b22;border:1px solid #21262d;border-radius:8px;padding:12px 18px;font-size:13px;z-index:999;opacity:0;transition:opacity .3s;pointer-events:none}
.toast.show{opacity:1}
.empty{text-align:center;padding:48px 0;color:#8b949e;font-size:14px}
.tags-row{display:flex;gap:4px;flex-wrap:wrap;margin-top:4px}
.tag{font-size:10px;padding:2px 7px;border-radius:10px;background:#21262d;color:#8b949e}
</style>
</head>
<body>
<div class="hdr">
  <div>
    <h1>quant-log <span>·</span> 量化回测日志台</h1>
    <div class="sub">记录每次回测 · 版本对比 · 一键生成 AI 分析上下文</div>
  </div>
  <div style="margin-left:auto;display:flex;gap:8px">
    <button class="btn primary" onclick="showAddModal()">+ 记录回测</button>
  </div>
</div>

<div class="wrap">
  <div class="grid">
    <!-- left: run list -->
    <div>
      <div class="card">
        <div class="card-title" style="display:flex;justify-content:space-between">
          <span>回测记录 <span id="run-count" style="color:#58a6ff"></span></span>
          <span id="compare-hint" style="color:#56d364;display:none">已选A，点击另一条选B</span>
        </div>
        <div class="toolbar" style="margin-bottom:12px">
          <input id="search" placeholder="搜索名称…" oninput="renderList()" style="flex:1"/>
          <button class="btn green" id="cmp-btn" onclick="startCompare()" title="选择两条记录进行对比">对比</button>
        </div>
        <div id="run-list"><div class="empty">暂无记录<br>点击「+ 记录回测」开始</div></div>
      </div>
    </div>

    <!-- right: detail -->
    <div id="detail-panel">
      <div class="card"><div class="empty" style="padding:60px 0">← 点击左侧记录查看详情</div></div>
    </div>
  </div>
</div>

<!-- Add modal -->
<div id="modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:100;overflow-y:auto">
  <div style="max-width:600px;margin:40px auto;background:#161b22;border:1px solid #30363d;border-radius:12px;padding:24px">
    <div style="font-size:16px;font-weight:700;margin-bottom:16px">记录一次回测</div>
    <div class="form-group"><label>策略名称 *</label><input id="f-name" placeholder="双均线_v3"/></div>
    <div class="row2">
      <div class="form-group"><label>平台</label>
        <select id="f-platform"><option>joinquant</option><option>ricequant</option><option>backtrader</option><option>other</option></select>
      </div>
      <div class="form-group"><label>标签（逗号分隔）</label><input id="f-tags" placeholder="趋势,多因子"/></div>
    </div>
    <div class="row2">
      <div class="form-group"><label>回测开始</label><input id="f-start" placeholder="2020-01-01"/></div>
      <div class="form-group"><label>回测结束</label><input id="f-end" placeholder="2024-12-31"/></div>
    </div>
    <div class="form-group"><label>核心指标（每行一个，格式：指标名=值，支持中英文）</label>
      <textarea id="f-metrics" rows="5" placeholder="年化收益率=0.152\n夏普比率=1.23\n最大回撤=-0.18\n胜率=0.54\n年化波动率=0.21"></textarea>
    </div>
    <div class="form-group"><label>参数（每行 key=value，可选）</label>
      <textarea id="f-params" rows="3" placeholder="ma_short=5\nma_long=20\nstop_loss=0.05"></textarea>
    </div>
    <div class="form-group"><label>本次修改说明 / 备注</label>
      <textarea id="f-notes" rows="2" placeholder="增加了动态止损，MA周期改为5/20"></textarea>
    </div>
    <div class="form-group"><label>策略代码（可选，粘贴后 AI 分析更精准）</label>
      <textarea id="f-code" rows="6" placeholder="def initialize(context): ..."></textarea>
    </div>
    <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:8px">
      <button class="btn" onclick="closeModal()">取消</button>
      <button class="btn primary" onclick="submitRun()">保存</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
let runs = [], selectedA = null, selectedB = null, compareMode = false, activeId = null;

async function load() {
  const r = await fetch('/api/runs');
  runs = await r.json();
  document.getElementById('run-count').textContent = `(${runs.length})`;
  renderList();
}

function renderList() {
  const q = document.getElementById('search').value.toLowerCase();
  const filtered = runs.filter(r =>
    r.name.toLowerCase().includes(q) || (r.tags||[]).some(t => t.toLowerCase().includes(q))
  );
  const el = document.getElementById('run-list');
  if (!filtered.length) { el.innerHTML = '<div class="empty">无匹配记录</div>'; return; }
  el.innerHTML = filtered.map(r => {
    const m = r.metrics || {};
    const ann = fmtM('annualized_return', m.annualized_return);
    const sha = fmtM('sharpe', m.sharpe);
    const mdd = fmtM('max_drawdown', m.max_drawdown);
    const isA = selectedA && selectedA.id === r.id;
    const isB = selectedB && selectedB.id === r.id;
    const cls = isA ? 'active' : (isB ? 'selected-b' : (activeId === r.id ? 'active' : ''));
    return `<div class="run-row ${cls}" onclick="onRowClick('${r.id}')">
      <div style="flex:1;min-width:0">
        <div style="display:flex;align-items:center;gap:6px">
          <div class="run-name">${r.name}</div>
          ${isA ? '<span class="badge" style="background:#0d419d;color:#58a6ff">A</span>' : ''}
          ${isB ? '<span class="badge" style="background:#0a3d0a;color:#56d364">B</span>' : ''}
        </div>
        <div class="run-meta">${r.created_at.slice(0,16)} · ${r.platform}</div>
        ${(r.tags||[]).length ? '<div class="tags-row">'+r.tags.map(t=>'<span class="tag">'+t+'</span>').join('')+'</div>' : ''}
        <div style="font-size:12px;color:#8b949e;margin-top:3px">${ann ? '年化'+ann : ''} ${sha ? '夏普'+sha : ''} ${mdd ? 'MDD'+mdd : ''}</div>
      </div>
    </div>`;
  }).join('');
}

function onRowClick(id) {
  if (compareMode) {
    if (!selectedA) { selectedA = runs.find(r=>r.id===id); renderList(); }
    else if (!selectedB && id !== selectedA.id) {
      selectedB = runs.find(r=>r.id===id);
      renderList();
      showCompare();
      compareMode = false;
      document.getElementById('compare-hint').style.display = 'none';
    }
    return;
  }
  activeId = id;
  renderList();
  showDetail(id);
}

function startCompare() {
  compareMode = true; selectedA = null; selectedB = null;
  document.getElementById('compare-hint').style.display = '';
  toast('请点击选择 A 版本，再点击选择 B 版本');
}

async function showDetail(id) {
  const r = await fetch('/api/run?id=' + id).then(r=>r.json());
  const m = r.metrics || {};
  const metricKeys = ['annualized_return','total_return','sharpe','max_drawdown','win_rate','volatility','alpha','beta','calmar','sortino'];
  const cnMap = {annualized_return:'年化收益',total_return:'累计收益',sharpe:'夏普比率',max_drawdown:'最大回撤',win_rate:'胜率',volatility:'波动率',alpha:'Alpha',beta:'Beta',calmar:'Calmar',sortino:'Sortino'};
  const colorFor = (k, v) => {
    if (v == null) return '#8b949e';
    if (k === 'max_drawdown') return v < -0.2 ? '#f85149' : v < -0.1 ? '#f9a825' : '#56d364';
    if (k === 'sharpe') return v > 1.5 ? '#56d364' : v > 1 ? '#f9a825' : '#f85149';
    if (k === 'annualized_return') return v > 0.15 ? '#56d364' : v > 0 ? '#f9a825' : '#f85149';
    return '#58a6ff';
  };
  const metricsHTML = metricKeys.filter(k => m[k] != null).map(k =>
    `<div class="m-card"><div class="m-name">${cnMap[k]||k}</div>
     <div class="m-val" style="color:${colorFor(k,m[k])}">${fmtM(k,m[k])}</div></div>`
  ).join('');

  document.getElementById('detail-panel').innerHTML = `
  <div class="card">
    <div style="display:flex;align-items:flex-start;gap:10px;margin-bottom:12px">
      <div style="flex:1">
        <div style="font-size:18px;font-weight:800">${r.name}</div>
        <div style="font-size:12px;color:#8b949e;margin-top:3px">
          ${r.created_at.slice(0,16)} · ${r.platform}
          ${r.backtest_start ? ` · 回测 ${r.backtest_start}~${r.backtest_end}` : ''}
        </div>
        ${(r.tags||[]).length ? '<div class="tags-row">'+r.tags.map(t=>'<span class="tag">'+t+'</span>').join('')+'</div>' : ''}
      </div>
      <button class="btn danger" onclick="deleteRun('${r.id}')">删除</button>
    </div>

    <div class="tabs">
      <div class="tab active" onclick="switchTab(this,'t-metrics')">指标</div>
      <div class="tab" onclick="switchTab(this,'t-ai')">AI 上下文</div>
      ${r.code ? '<div class="tab" onclick="switchTab(this,\\'t-code\\')">代码</div>' : ''}
      <div class="tab" onclick="switchTab(this,'t-notes')">备注</div>
    </div>

    <div class="tab-pane active" id="t-metrics">
      <div class="metric-grid">${metricsHTML || '<div style="color:#8b949e;font-size:13px">暂无指标数据</div>'}</div>
      ${r.params && Object.keys(r.params).length ? '<div style="margin-top:14px;font-size:12px;color:#8b949e">参数：'+Object.entries(r.params).map(([k,v])=>'<span style="margin-right:12px">'+k+'='+v+'</span>').join('')+'</div>' : ''}
    </div>

    <div class="tab-pane" id="t-ai">
      <div style="display:flex;gap:8px;margin-bottom:10px;flex-wrap:wrap">
        <button class="btn primary" onclick="loadAI('${r.id}',null)">生成 AI 上下文</button>
        <select id="baseline-sel" style="flex:1;min-width:120px">
          <option value="">（可选）与某版本对比</option>
          ${runs.filter(x=>x.id!==r.id).map(x=>'<option value="'+x.id+'">'+x.name+'</option>').join('')}
        </select>
        <button class="btn" onclick="loadAI('${r.id}', document.getElementById('baseline-sel').value||null)">带对比生成</button>
      </div>
      <div id="ai-output" style="color:#8b949e;font-size:13px">点击按钮生成…</div>
    </div>

    ${r.code ? '<div class="tab-pane" id="t-code"><pre style="background:#0d1117;padding:12px;border-radius:8px;font-size:12px;overflow-x:auto;white-space:pre-wrap;color:#cdd9e5;max-height:400px;overflow-y:auto">'+escHtml(r.code)+'</pre></div>' : ''}

    <div class="tab-pane" id="t-notes">
      <textarea id="notes-ta" rows="4" style="margin-bottom:8px">${r.notes||''}</textarea>
      <button class="btn primary" onclick="saveNotes('${r.id}')">保存备注</button>
    </div>
  </div>`;
}

async function showCompare() {
  if (!selectedA || !selectedB) return;
  const r = await fetch(`/api/compare?a=${selectedA.id}&b=${selectedB.id}`).then(r=>r.json());
  const cnMap = {annualized_return:'年化收益',total_return:'累计收益',sharpe:'夏普比率',max_drawdown:'最大回撤',win_rate:'胜率',volatility:'波动率',alpha:'Alpha',beta:'Beta',calmar:'Calmar',sortino:'Sortino'};
  document.getElementById('detail-panel').innerHTML = `
  <div class="card">
    <div style="font-size:16px;font-weight:800;margin-bottom:4px">版本对比</div>
    <div style="font-size:13px;color:#8b949e;margin-bottom:4px">${r.run_a.name} → ${r.run_b.name}</div>
    <div style="font-size:13px;margin-bottom:16px">${r.summary}</div>
    <table class="diff-table">
      <tr><th>指标</th><th>${r.run_a.name}</th><th>${r.run_b.name}</th><th>变化</th></tr>
      ${r.diffs.map(d => {
        const cn = cnMap[d.metric] || d.metric;
        const va = d.a != null ? fmtM(d.metric, d.a) : 'N/A';
        const vb = d.b != null ? fmtM(d.metric, d.b) : 'N/A';
        let diff_s = '—', cls = 'neutral';
        if (d.diff != null) {
          const isPct = ['annualized_return','total_return','max_drawdown','win_rate','volatility'].includes(d.metric);
          diff_s = isPct ? (d.diff*100).toFixed(2)+'pct' : d.diff.toFixed(4);
          if (d.diff > 0) diff_s = '+' + diff_s;
          cls = d.better ? 'up' : 'down';
        }
        return `<tr><td>${cn}</td><td>${va}</td><td>${vb}</td><td class="${cls}">${diff_s}</td></tr>`;
      }).join('')}
    </table>
    <div style="margin-top:16px;display:flex;gap:8px">
      <button class="btn primary" onclick="loadAI('${selectedB.id}','${selectedA.id}')">生成 AI 对比分析上下文</button>
      <button class="btn" onclick="selectedA=null;selectedB=null;renderList();document.getElementById('detail-panel').innerHTML='<div class=card><div class=empty style=padding:60px>← 点击左侧记录查看详情</div></div>'">清除对比</button>
    </div>
    <div id="ai-output" style="margin-top:12px;color:#8b949e;font-size:13px"></div>
  </div>`;
}

async function loadAI(id, baseline) {
  document.getElementById('ai-output').innerHTML = '<div style="color:#8b949e">生成中…</div>';
  const url = '/api/ai?id=' + id + (baseline ? '&baseline=' + baseline : '');
  const r = await fetch(url).then(r=>r.json());
  document.getElementById('ai-output').innerHTML =
    `<div class="ai-box">${escHtml(r.context)}</div>
     <button class="btn primary" style="margin-top:8px" onclick="copyText(${JSON.stringify(r.context)})">📋 一键复制，去粘给 Claude</button>`;
}

function copyText(t) {
  navigator.clipboard.writeText(t).then(() => toast('✅ 已复制！打开 Claude 直接粘贴'));
}

async function saveNotes(id) {
  const notes = document.getElementById('notes-ta').value;
  await fetch('/api/notes', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({id, notes})});
  toast('备注已保存');
  runs = await fetch('/api/runs').then(r=>r.json());
  document.getElementById('run-count').textContent = `(${runs.length})`;
  renderList();
}

async function deleteRun(id) {
  if (!confirm('确认删除？')) return;
  await fetch('/api/run?id='+id, {method:'DELETE'});
  activeId = null;
  document.getElementById('detail-panel').innerHTML = '<div class="card"><div class="empty" style="padding:60px">← 点击左侧记录查看详情</div></div>';
  await load();
  toast('已删除');
}

function switchTab(el, paneId) {
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('active'));
  document.querySelectorAll('.tab-pane').forEach(p=>p.classList.remove('active'));
  el.classList.add('active');
  const pane = document.getElementById(paneId);
  if (pane) pane.classList.add('active');
}

function showAddModal() { document.getElementById('modal').style.display = ''; }
function closeModal() { document.getElementById('modal').style.display = 'none'; }

async function submitRun() {
  const name = document.getElementById('f-name').value.trim();
  if (!name) { toast('❌ 请填写策略名称'); return; }
  const metricsRaw = document.getElementById('f-metrics').value.trim();
  const paramsRaw = document.getElementById('f-params').value.trim();
  const parsePairs = s => {
    const obj = {};
    s.split(/\\n|,/).map(l=>l.trim()).filter(Boolean).forEach(l => {
      const [k,...rest] = l.split('=');
      if (k && rest.length) obj[k.trim()] = rest.join('=').trim();
    });
    return obj;
  };
  const body = {
    name,
    platform: document.getElementById('f-platform').value,
    backtest_start: document.getElementById('f-start').value,
    backtest_end: document.getElementById('f-end').value,
    tags: document.getElementById('f-tags').value.split(',').map(t=>t.trim()).filter(Boolean),
    metrics: parsePairs(metricsRaw),
    params: parsePairs(paramsRaw),
    notes: document.getElementById('f-notes').value,
    code: document.getElementById('f-code').value,
  };
  const r = await fetch('/api/run', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const run = await r.json();
  closeModal();
  ['f-name','f-metrics','f-params','f-notes','f-code','f-start','f-end','f-tags'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  await load();
  activeId = run.id;
  renderList();
  showDetail(run.id);
  toast('✅ 已记录：' + run.name);
}

function fmtM(k, v) {
  if (v == null) return '';
  const pct = ['annualized_return','total_return','max_drawdown','win_rate','volatility'];
  if (pct.includes(k)) return (v*100).toFixed(2)+'%';
  return parseFloat(v).toFixed(4);
}

function escHtml(s) {
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg; el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 2500);
}

load();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    server = HTTPServer(("", PORT), Handler)
    print(f"quant-log running → http://localhost:{PORT}")
    server.serve_forever()
