#!/usr/bin/env python3
"""
KB Staging Dashboard — local web UI for querying 10xDotIn KB handles.
Run: python dashboard.py
Then open: http://localhost:8765
"""

import http.server
import io
import json
import os
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "Users/p/Downloads/INTERNAL_ADMIN_KB/INTERNAL_ADMIN_KB"))
sys.path.insert(0, "C:/Users/p/Downloads/INTERNAL_ADMIN_KB/INTERNAL_ADMIN_KB")

API_BASE = "https://api.arjun.tv"
PORT = 8765

os.environ.setdefault("KB_COGNITO_USERNAME", "arjun.m@openanalyst.com")

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KB Staging Dashboard</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background: #0f1117; color: #e2e8f0; min-height: 100vh; }
  header { background: #1a1d27; border-bottom: 1px solid #2d3148;
           padding: 16px 32px; display: flex; align-items: center; gap: 12px; }
  header h1 { font-size: 18px; font-weight: 600; color: #fff; }
  header span { font-size: 12px; color: #6b7280; background: #2d3148;
                padding: 3px 8px; border-radius: 4px; }
  .main { max-width: 1100px; margin: 0 auto; padding: 32px 24px; }
  .section-title { font-size: 13px; font-weight: 600; color: #6b7280;
                   text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 12px; }
  .handles-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
                  gap: 12px; margin-bottom: 40px; }
  .handle-card { background: #1a1d27; border: 1px solid #2d3148; border-radius: 8px;
                 padding: 16px; cursor: pointer; transition: all 0.15s; }
  .handle-card:hover { border-color: #4f6ef7; background: #1e2235; }
  .handle-card.active { border-color: #4f6ef7; background: #1e2235; }
  .handle-card .name { font-size: 13px; font-weight: 600; color: #a5b4fc; margin-bottom: 8px; }
  .handle-card .stats { font-size: 12px; color: #6b7280; }
  .handle-card .stats span { color: #e2e8f0; font-weight: 600; }
  .badge { display: inline-block; font-size: 10px; padding: 2px 6px; border-radius: 3px;
           background: #22c55e22; color: #22c55e; margin-top: 6px; }
  .query-box { background: #1a1d27; border: 1px solid #2d3148; border-radius: 10px;
               padding: 24px; margin-bottom: 32px; }
  .query-row { display: flex; gap: 12px; align-items: flex-end; }
  .query-row select { background: #0f1117; border: 1px solid #2d3148; color: #e2e8f0;
                      padding: 10px 14px; border-radius: 6px; font-size: 14px; min-width: 200px; }
  .query-row input { flex: 1; background: #0f1117; border: 1px solid #2d3148; color: #e2e8f0;
                     padding: 10px 14px; border-radius: 6px; font-size: 14px; }
  .query-row input:focus, .query-row select:focus { outline: none; border-color: #4f6ef7; }
  .query-row button { background: #4f6ef7; color: #fff; border: none; padding: 10px 24px;
                      border-radius: 6px; font-size: 14px; font-weight: 600; cursor: pointer; }
  .query-row button:hover { background: #3d5ce6; }
  .query-row button:disabled { background: #2d3148; color: #6b7280; cursor: not-allowed; }
  .results { margin-top: 0; }
  .result-meta { font-size: 12px; color: #6b7280; margin-bottom: 16px; }
  .result-meta span { color: #a5b4fc; }
  .result-item { background: #1a1d27; border: 1px solid #2d3148; border-radius: 8px;
                 padding: 16px; margin-bottom: 10px; }
  .result-item .title { font-size: 14px; font-weight: 600; color: #fff; margin-bottom: 6px; }
  .result-item .score-row { display: flex; gap: 12px; margin-bottom: 8px; }
  .result-item .score { font-size: 11px; color: #6b7280; }
  .score-high { color: #22c55e !important; }
  .score-med  { color: #f59e0b !important; }
  .score-low  { color: #ef4444 !important; }
  .result-item .excerpt { font-size: 13px; color: #9ca3af; line-height: 1.6; }
  .error-box { background: #2d1b1b; border: 1px solid #ef4444; border-radius: 8px;
               padding: 16px; color: #fca5a5; font-size: 13px; margin-top: 16px; }
  .spinner { display: inline-block; width: 14px; height: 14px; border: 2px solid #4f6ef7;
             border-top-color: transparent; border-radius: 50%; animation: spin 0.7s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .mode-badge { font-size: 11px; padding: 2px 8px; border-radius: 3px; font-weight: 600; }
  .mode-vector { background: #4f6ef722; color: #a5b4fc; }
  .mode-low    { background: #ef444422; color: #fca5a5; }
  .empty-state { text-align: center; padding: 60px 0; color: #4b5563; }
  .empty-state .icon { font-size: 40px; margin-bottom: 12px; }
</style>
</head>
<body>
<header>
  <h1>KB Staging Dashboard</h1>
  <span id="account-badge">loading...</span>
</header>
<div class="main">
  <div class="section-title">Your Handles</div>
  <div class="handles-grid" id="handles-grid">
    <div style="color:#6b7280;font-size:13px">Loading handles...</div>
  </div>

  <div class="section-title">Query Knowledge Base</div>
  <div class="query-box">
    <div class="query-row">
      <select id="handle-select"><option value="">Select handle...</option></select>
      <input id="query-input" type="text" placeholder="Ask anything — e.g. how do I scale Meta ads?" />
      <button id="ask-btn" onclick="runQuery()">Ask</button>
    </div>
  </div>

  <div id="results-area">
    <div class="empty-state">
      <div class="icon">&#128269;</div>
      <div>Select a handle and ask a question</div>
    </div>
  </div>
</div>

<script>
let handlesData = [];

async function load() {
  try {
    const r = await fetch('/api/handles');
    const data = await r.json();
    if (data.error) { showError(data.error); return; }
    handlesData = data.handles;
    renderHandles(data.handles);
    renderSelect(data.handles);
    document.getElementById('account-badge').textContent =
      data.username + ' · staging';
  } catch(e) { showError(e.message); }
}

function renderHandles(handles) {
  const grid = document.getElementById('handles-grid');
  if (!handles.length) { grid.innerHTML = '<div style="color:#6b7280;font-size:13px">No handles found.</div>'; return; }
  grid.innerHTML = handles.map(h => `
    <div class="handle-card" onclick="selectHandle('${h.handle}')">
      <div class="name">${h.handle}</div>
      <div class="stats">
        <span>${h.docs}</span> docs &nbsp;·&nbsp; <span>${h.chunks}</span> chunks
      </div>
      <div class="badge">INDEXED</div>
    </div>
  `).join('');
}

function renderSelect(handles) {
  const sel = document.getElementById('handle-select');
  sel.innerHTML = '<option value="">Select handle...</option>' +
    handles.map(h => `<option value="${h.handle}">${h.handle} (${h.docs} docs)</option>`).join('');
}

function selectHandle(handle) {
  document.getElementById('handle-select').value = handle;
  document.querySelectorAll('.handle-card').forEach(c => c.classList.remove('active'));
  event.currentTarget.classList.add('active');
  document.getElementById('query-input').focus();
}

async function runQuery() {
  const handle = document.getElementById('handle-select').value;
  const query  = document.getElementById('query-input').value.trim();
  if (!handle) { alert('Please select a handle first.'); return; }
  if (!query)  { alert('Please enter a question.'); return; }

  const btn = document.getElementById('ask-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>';
  document.getElementById('results-area').innerHTML =
    '<div style="color:#6b7280;font-size:13px;padding:20px 0">Querying ' + handle + '...</div>';

  try {
    const r = await fetch('/api/query', {
      method: 'POST',
      headers: {'content-type': 'application/json'},
      body: JSON.stringify({ handle, query, limit: 5 })
    });
    const data = await r.json();
    if (data.error) { showError(data.error); return; }
    renderResults(data, query, handle);
  } catch(e) { showError(e.message); }
  finally {
    btn.disabled = false;
    btn.textContent = 'Ask';
  }
}

function renderResults(data, query, handle) {
  const results = data.results || [];
  const mode = data.retrievalMode || '?';
  const modeClass = mode.includes('low') ? 'mode-low' : 'mode-vector';

  if (!results.length) {
    document.getElementById('results-area').innerHTML = `
      <div class="result-meta">
        Handle: <span>${handle}</span> &nbsp;·&nbsp;
        Mode: <span class="mode-badge ${modeClass}">${mode}</span> &nbsp;·&nbsp;
        No results returned
      </div>
      <div class="empty-state"><div>No matching content found for this query.</div></div>`;
    return;
  }

  const items = results.map(r => {
    const score = r.score || 0;
    const scoreClass = score >= 0.4 ? 'score-high' : score >= 0.2 ? 'score-med' : 'score-low';
    const excerpt = (r.excerpt || r.content || '').substring(0, 400);
    return `
      <div class="result-item">
        <div class="title">${r.title || 'Untitled'}</div>
        <div class="score-row">
          <div class="score">Score: <span class="${scoreClass}">${score.toFixed(3)}</span></div>
          ${r.topic ? `<div class="score">Topic: <span>${r.topic}</span></div>` : ''}
        </div>
        <div class="excerpt">${excerpt}${excerpt.length >= 400 ? '...' : ''}</div>
      </div>`;
  }).join('');

  document.getElementById('results-area').innerHTML = `
    <div class="result-meta">
      Handle: <span>${handle}</span> &nbsp;·&nbsp;
      Mode: <span class="mode-badge ${modeClass}">${mode}</span> &nbsp;·&nbsp;
      <span>${results.length}</span> results &nbsp;·&nbsp;
      ${data.tookMs || 0}ms
    </div>
    <div class="results">${items}</div>`;
}

function showError(msg) {
  document.getElementById('results-area').innerHTML =
    `<div class="error-box"><strong>Error:</strong> ${msg}</div>`;
}

document.getElementById('query-input').addEventListener('keydown', e => {
  if (e.key === 'Enter') runQuery();
});

load();
</script>
</body>
</html>
"""


def get_jwt():
    from tools.lib import auth_helper
    return auth_helper.get_jwt()


def api_get(jwt, path):
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        headers={"authorization": f"Bearer {jwt}"}
    )
    resp = urllib.request.urlopen(req, timeout=15)
    return json.loads(resp.read())


def api_post(jwt, path, body):
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=json.dumps(body).encode(),
        headers={"authorization": f"Bearer {jwt}", "content-type": "application/json"},
        method="POST"
    )
    resp = urllib.request.urlopen(req, timeout=15)
    return json.loads(resp.read())


class Handler(http.server.BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        pass  # silence access logs

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        elif self.path == "/api/handles":
            try:
                jwt = get_jwt()
                data = api_get(jwt, "/v2/handles")
                handles_raw = data.get("handles", [])
                result = []
                for h in handles_raw:
                    handle = h.get("handle")
                    try:
                        docs_data = api_get(jwt, f"/v2/handles/{handle}/knowledge/documents")
                        docs = docs_data.get("documents", [])
                        chunks = sum(d.get("chunkCount", 0) for d in docs)
                        indexed = sum(1 for d in docs if d.get("status") == "INDEXED")
                        result.append({"handle": handle, "docs": indexed, "chunks": chunks})
                    except Exception:
                        result.append({"handle": handle, "docs": "?", "chunks": "?"})
                username = os.environ.get("KB_COGNITO_USERNAME", "unknown")
                self.send_json({"handles": result, "username": username})
            except Exception as e:
                self.send_json({"error": str(e)})

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/api/query":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length))
            handle = body.get("handle")
            query  = body.get("query")
            limit  = body.get("limit", 5)
            try:
                jwt = get_jwt()
                data = api_post(jwt, f"/v2/handles/{handle}/knowledge/query",
                                {"query": query, "limit": limit})
                self.send_json(data)
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="replace")
                self.send_json({"error": f"HTTP {e.code}: {err_body[:200]}"})
            except Exception as e:
                self.send_json({"error": str(e)})
        else:
            self.send_response(404)
            self.end_headers()


def main():
    if not os.environ.get("KB_COGNITO_PASSWORD"):
        print("ERROR: KB_COGNITO_PASSWORD env var not set.")
        print("Run: set KB_COGNITO_PASSWORD=<your-password>  (Windows)")
        print("  or export KB_COGNITO_PASSWORD=<your-password>  (bash)")
        sys.exit(1)

    server = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://localhost:{PORT}"
    print(f"KB Dashboard running at {url}")
    print("Press Ctrl+C to stop.\n")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
