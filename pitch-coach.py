#!/usr/bin/env python3
"""
Pitch Coach — AI coaching tool built on top of KB handles.
Queries copywriting-offers-funnels + coaching-consulting in parallel,
synthesises results into actionable pitch coaching.

Run: python pitch-coach.py
Open: http://localhost:8766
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

sys.path.insert(0, "C:/Users/p/Downloads/INTERNAL_ADMIN_KB/INTERNAL_ADMIN_KB")

API_BASE = "https://api.arjun.tv"
PORT = 8766

os.environ.setdefault("KB_COGNITO_USERNAME", "arjun.m@openanalyst.com")

LOGIN_MODAL = """
<div id="login-overlay" style="display:none;position:fixed;inset:0;background:#000000cc;
     z-index:1000;display:flex;align-items:center;justify-content:center;">
  <div style="background:#1a1d27;border:1px solid #2d3148;border-radius:12px;
              padding:32px;width:380px;box-shadow:0 20px 60px #00000088;">
    <h2 style="font-size:16px;font-weight:700;color:#fff;margin-bottom:4px;">Sign in to your KB</h2>
    <p style="font-size:12px;color:#6b7280;margin-bottom:24px;">Enter your 10xDotIn credentials</p>
    <label style="display:block;font-size:12px;color:#9ca3af;margin-bottom:6px;">Email</label>
    <input id="login-user" type="email" value=""
      style="width:100%;background:#0f1117;border:1px solid #2d3148;color:#e2e8f0;
             padding:10px 12px;border-radius:6px;font-size:13px;margin-bottom:14px;" />
    <label style="display:block;font-size:12px;color:#9ca3af;margin-bottom:6px;">Password</label>
    <input id="login-pass" type="password"
      style="width:100%;background:#0f1117;border:1px solid #2d3148;color:#e2e8f0;
             padding:10px 12px;border-radius:6px;font-size:13px;margin-bottom:20px;" />
    <div id="login-error" style="display:none;background:#2d1b1b;border:1px solid #ef444466;
         border-radius:6px;padding:10px 12px;color:#fca5a5;font-size:12px;margin-bottom:14px;"></div>
    <button onclick="doLogin()"
      style="width:100%;background:linear-gradient(135deg,#4f6ef7,#7c3aed);color:#fff;
             border:none;padding:11px;border-radius:8px;font-size:14px;font-weight:700;cursor:pointer;">
      Sign In
    </button>
  </div>
</div>
<script>
function showLogin() {
  document.getElementById('login-overlay').style.display = 'flex';
  const u = document.getElementById('login-user');
  if (!u.value) u.value = currentUser || '';
  document.getElementById('login-pass').value = '';
  document.getElementById('login-error').style.display = 'none';
}
function hideLogin() {
  document.getElementById('login-overlay').style.display = 'none';
}
async function doLogin() {
  const user = document.getElementById('login-user').value.trim();
  const pass = document.getElementById('login-pass').value;
  if (!user || !pass) {
    showLoginError('Both fields are required.');
    return;
  }
  try {
    const r = await fetch('/api/login', {
      method: 'POST',
      headers: {'content-type': 'application/json'},
      body: JSON.stringify({ username: user, password: pass })
    });
    const d = await r.json();
    if (d.error) { showLoginError(d.error); return; }
    currentUser = user;
    document.getElementById('account-btn').textContent = user.split('@')[0];
    hideLogin();
  } catch(e) { showLoginError(e.message); }
}
function showLoginError(msg) {
  const el = document.getElementById('login-error');
  el.textContent = msg;
  el.style.display = 'block';
}
document.getElementById('login-pass') && document.getElementById('login-pass').addEventListener('keydown', e => {
  if (e.key === 'Enter') doLogin();
});
</script>
"""

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Pitch Coach</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background: #0f1117; color: #e2e8f0; min-height: 100vh; }

  header { background: #1a1d27; border-bottom: 1px solid #2d3148;
           padding: 16px 32px; display: flex; align-items: center; gap: 16px; }
  header .logo { font-size: 22px; }
  header h1 { font-size: 18px; font-weight: 700; color: #fff; }
  header p  { font-size: 12px; color: #6b7280; margin-top: 2px; }
  .tag { font-size: 11px; background: #4f6ef722; color: #a5b4fc;
         padding: 2px 8px; border-radius: 4px; border: 1px solid #4f6ef744; }

  .layout { display: grid; grid-template-columns: 360px 1fr; min-height: calc(100vh - 65px); }

  /* LEFT PANEL */
  .left { background: #13151f; border-right: 1px solid #2d3148; padding: 24px; }
  .left h2 { font-size: 13px; font-weight: 600; color: #6b7280;
             text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 16px; }
  label { display: block; font-size: 13px; color: #9ca3af; margin-bottom: 6px; margin-top: 16px; }
  label:first-of-type { margin-top: 0; }
  input, textarea, select {
    width: 100%; background: #1a1d27; border: 1px solid #2d3148;
    color: #e2e8f0; padding: 10px 12px; border-radius: 6px; font-size: 13px;
    font-family: inherit; resize: vertical;
  }
  input:focus, textarea:focus, select:focus { outline: none; border-color: #4f6ef7; }
  textarea { min-height: 90px; }

  .coach-btn { width: 100%; margin-top: 20px; background: linear-gradient(135deg, #4f6ef7, #7c3aed);
               color: #fff; border: none; padding: 12px; border-radius: 8px;
               font-size: 15px; font-weight: 700; cursor: pointer; letter-spacing: 0.02em; }
  .coach-btn:hover { opacity: 0.92; }
  .coach-btn:disabled { background: #2d3148; color: #4b5563; cursor: not-allowed; }

  .sources { margin-top: 20px; padding-top: 20px; border-top: 1px solid #2d3148; }
  .sources h2 { margin-bottom: 12px; }
  .source-item { display: flex; align-items: center; gap: 8px; font-size: 12px;
                 color: #6b7280; margin-bottom: 8px; }
  .dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
  .dot-copy { background: #4f6ef7; }
  .dot-coach { background: #a855f7; }

  /* RIGHT PANEL */
  .right { padding: 32px; overflow-y: auto; }

  .empty-state { display: flex; flex-direction: column; align-items: center;
                 justify-content: center; height: 100%; color: #374151; text-align: center;
                 padding: 60px; }
  .empty-state .icon { font-size: 56px; margin-bottom: 16px; }
  .empty-state h3 { font-size: 16px; color: #4b5563; margin-bottom: 8px; }
  .empty-state p  { font-size: 13px; color: #374151; line-height: 1.6; max-width: 400px; }

  .result-header { margin-bottom: 28px; }
  .result-header h2 { font-size: 20px; font-weight: 700; color: #fff; margin-bottom: 4px; }
  .result-header .meta { font-size: 12px; color: #6b7280; }

  .section { margin-bottom: 28px; }
  .section-header { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
  .section-icon { font-size: 20px; }
  .section-title { font-size: 15px; font-weight: 700; color: #fff; }
  .section-source { font-size: 11px; color: #6b7280; background: #1a1d27;
                    padding: 2px 8px; border-radius: 4px; border: 1px solid #2d3148; }

  .tip-card { background: #1a1d27; border: 1px solid #2d3148; border-radius: 8px;
              padding: 14px 16px; margin-bottom: 10px; border-left: 3px solid #4f6ef7; }
  .tip-card.purple { border-left-color: #a855f7; }
  .tip-card .tip-title { font-size: 13px; font-weight: 600; color: #e2e8f0; margin-bottom: 6px; }
  .tip-card .tip-body  { font-size: 13px; color: #9ca3af; line-height: 1.65; }
  .tip-card .tip-src   { font-size: 11px; color: #4b5563; margin-top: 8px; font-style: italic; }

  .score-pill { display: inline-block; font-size: 10px; font-weight: 600;
                padding: 2px 7px; border-radius: 10px; margin-left: 8px; }
  .score-high { background: #22c55e22; color: #22c55e; }
  .score-med  { background: #f59e0b22; color: #f59e0b; }

  .divider { border: none; border-top: 1px solid #2d3148; margin: 28px 0; }

  .action-plan { background: linear-gradient(135deg, #1e1b4b, #1a1d27);
                 border: 1px solid #4f6ef744; border-radius: 10px; padding: 20px; }
  .action-plan h3 { font-size: 14px; font-weight: 700; color: #a5b4fc; margin-bottom: 14px; }
  .action-step { display: flex; gap: 12px; margin-bottom: 12px; }
  .step-num { width: 24px; height: 24px; background: #4f6ef7; border-radius: 50%;
              display: flex; align-items: center; justify-content: center;
              font-size: 11px; font-weight: 700; flex-shrink: 0; }
  .step-text { font-size: 13px; color: #c7d2fe; line-height: 1.6; }

  .spinner { display: inline-block; width: 16px; height: 16px; border: 2px solid #fff;
             border-top-color: transparent; border-radius: 50%;
             animation: spin 0.7s linear infinite; vertical-align: middle; margin-right: 8px; }
  @keyframes spin { to { transform: rotate(360deg); } }

  .error-box { background: #2d1b1b; border: 1px solid #ef444466; border-radius: 8px;
               padding: 20px; color: #fca5a5; }
</style>
</head>
<body>
<header>
  <div class="logo">🎤</div>
  <div>
    <h1>Pitch Coach</h1>
    <p>Powered by your KB — Forbes Riley · Vinh Giang · Jon Benson</p>
  </div>
  <div style="margin-left:auto;display:flex;gap:8px;align-items:center">
    <span class="tag">copywriting-offers-funnels</span>
    <span class="tag">coaching-consulting</span>
    <button id="account-btn" onclick="showLogin()"
      style="background:#2d3148;border:1px solid #4b5563;color:#9ca3af;
             padding:6px 14px;border-radius:6px;font-size:12px;cursor:pointer;margin-left:8px;">
      {{ACCOUNT_LABEL}}
    </button>
  </div>
</header>

<div class="layout">
  <!-- LEFT -->
  <div class="left">
    <h2>Your Pitch Setup</h2>

    <label>What are you selling?</label>
    <input id="product" type="text" placeholder="e.g. AI automation service, coaching program..." />

    <label>Who is your audience?</label>
    <input id="audience" type="text" placeholder="e.g. small business owners, ecom founders..." />

    <label>Format</label>
    <select id="format">
      <option value="sales call">Sales call / discovery call</option>
      <option value="on-camera video pitch">On-camera video pitch</option>
      <option value="in-person presentation">In-person presentation</option>
      <option value="DM or cold outreach">DM or cold outreach</option>
      <option value="webinar or live presentation">Webinar / live presentation</option>
    </select>

    <label>Your biggest challenge</label>
    <textarea id="challenge" placeholder="e.g. I freeze up, I don't know how to handle objections, I ramble too much..."></textarea>

    <button class="coach-btn" id="coach-btn" onclick="getCoaching()">
      Get Coaching
    </button>

    <div class="sources">
      <h2>Knowledge Sources</h2>
      <div class="source-item"><div class="dot dot-copy"></div>Forbes Riley — Pitch Like A Pro</div>
      <div class="source-item"><div class="dot dot-copy"></div>Jon Benson — AI Copy Academy</div>
      <div class="source-item"><div class="dot dot-coach"></div>Vinh Giang — Stage Bundle</div>
      <div class="source-item"><div class="dot dot-coach"></div>Emily McDonald — MindCraft</div>
      <div class="source-item"><div class="dot dot-coach"></div>Rich Schefren — Zenith Mind OS</div>
    </div>
  </div>

  <!-- RIGHT -->
  <div class="right" id="right-panel">
    <div class="empty-state">
      <div class="icon">🎤</div>
      <h3>Your personal pitch coach</h3>
      <p>Fill in your pitch setup on the left and hit <strong>Get Coaching</strong>.
         I'll pull the best advice from Forbes Riley, Vinh Giang, and Jon Benson
         tailored to your situation.</p>
    </div>
  </div>
</div>

<script>
let currentUser = '{{CURRENT_USER}}';
if (!currentUser) { window.addEventListener('DOMContentLoaded', showLogin); }

async function getCoaching() {
  const product   = document.getElementById('product').value.trim();
  const audience  = document.getElementById('audience').value.trim();
  const format    = document.getElementById('format').value;
  const challenge = document.getElementById('challenge').value.trim();

  if (!product)   { alert('Please describe what you are selling.'); return; }
  if (!audience)  { alert('Please describe your audience.'); return; }

  const btn = document.getElementById('coach-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>Coaching...';

  document.getElementById('right-panel').innerHTML =
    '<div style="color:#6b7280;font-size:13px;padding:40px">Querying your knowledge base...</div>';

  try {
    const r = await fetch('/api/coach', {
      method: 'POST',
      headers: {'content-type': 'application/json'},
      body: JSON.stringify({ product, audience, format, challenge })
    });
    const data = await r.json();
    if (data.error) { showError(data.error); return; }
    renderCoaching(data, { product, audience, format, challenge });
  } catch(e) { showError(e.message); }
  finally {
    btn.disabled = false;
    btn.innerHTML = 'Get Coaching';
  }
}

function scorePill(score) {
  const cls = score >= 0.35 ? 'score-high' : 'score-med';
  return `<span class="score-pill ${cls}">${score.toFixed(2)}</span>`;
}

function renderCoaching(data, inputs) {
  const copyResults  = data.copywriting  || [];
  const coachResults = data.coaching     || [];

  const copyCards = copyResults.map(r => `
    <div class="tip-card">
      <div class="tip-title">${r.title} ${scorePill(r.score)}</div>
      <div class="tip-body">${r.excerpt}</div>
      <div class="tip-src">Source: copywriting-offers-funnels</div>
    </div>`).join('') || '<div style="color:#4b5563;font-size:13px">No results — try rephrasing your challenge.</div>';

  const coachCards = coachResults.map(r => `
    <div class="tip-card purple">
      <div class="tip-title">${r.title} ${scorePill(r.score)}</div>
      <div class="tip-body">${r.excerpt}</div>
      <div class="tip-src">Source: coaching-consulting</div>
    </div>`).join('') || '<div style="color:#4b5563;font-size:13px">No results — try rephrasing your challenge.</div>';

  const actionSteps = buildActionSteps(inputs, copyResults, coachResults);

  document.getElementById('right-panel').innerHTML = `
    <div class="result-header">
      <h2>Coaching: ${inputs.format} for ${inputs.product}</h2>
      <div class="meta">Audience: ${inputs.audience} &nbsp;·&nbsp;
        ${copyResults.length + coachResults.length} KB matches pulled</div>
    </div>

    <div class="section">
      <div class="section-header">
        <div class="section-icon">✍️</div>
        <div class="section-title">What to say — Pitch & Copy Framework</div>
        <div class="section-source">copywriting-offers-funnels</div>
      </div>
      ${copyCards}
    </div>

    <hr class="divider">

    <div class="section">
      <div class="section-header">
        <div class="section-icon">🎙️</div>
        <div class="section-title">How to deliver it — Voice, Body & Mindset</div>
        <div class="section-source">coaching-consulting</div>
      </div>
      ${coachCards}
    </div>

    <hr class="divider">

    <div class="action-plan">
      <h3>⚡ Your 5-Step Action Plan</h3>
      ${actionSteps}
    </div>`;
}

function buildActionSteps(inputs, copyR, coachR) {
  const steps = [
    `<strong>Define your hub</strong> — Before the pitch, get clear on the ONE outcome you want the audience to take. Everything else supports that.`,
    `<strong>Open with a relatability factor</strong> — Start with something that makes your ${inputs.audience} feel immediately understood. Use a pain point or shared experience.`,
    `<strong>Use the SpringBoard story</strong> — Connect your personal story to your ${inputs.product}. Why does this exist? Why you? Make it real.`,
    `<strong>Work on your vocal delivery</strong> — Vary your rate of speech, use strategic pauses, and match your vocal archetype to the energy of a ${inputs.format}.`,
    `<strong>Close with a single clear CTA</strong> — One ask. No confusion. Whether it's booking a call, clicking a link, or saying yes — make it obvious and easy.`,
  ];
  return steps.map((s, i) => `
    <div class="action-step">
      <div class="step-num">${i+1}</div>
      <div class="step-text">${s}</div>
    </div>`).join('');
}

function showError(msg) {
  document.getElementById('right-panel').innerHTML =
    `<div class="error-box"><strong>Error:</strong> ${msg}</div>`;
}

document.addEventListener('keydown', e => {
  if (e.key === 'Enter' && e.ctrlKey) getCoaching();
});
</script>
</body>
</html>"""


def get_jwt():
    from tools.lib import auth_helper
    return auth_helper.get_jwt()


def kb_query(jwt, handle, query, limit=4):
    req = urllib.request.Request(
        f"{API_BASE}/v2/handles/{handle}/knowledge/query",
        data=json.dumps({"query": query, "limit": limit}).encode(),
        headers={"authorization": f"Bearer {jwt}", "content-type": "application/json"},
        method="POST"
    )
    resp = urllib.request.urlopen(req, timeout=15)
    data = json.loads(resp.read())
    results = []
    for r in data.get("results", []):
        excerpt = (r.get("excerpt") or r.get("content") or "")[:350]
        results.append({
            "title":   r.get("title", "Untitled"),
            "score":   round(r.get("score", 0), 3),
            "excerpt": excerpt,
        })
    return results


class Handler(http.server.BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        pass

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            current_user = os.environ.get("KB_COGNITO_USERNAME", "")
            has_pass = bool(os.environ.get("KB_COGNITO_PASSWORD", ""))
            account_label = current_user.split("@")[0] if (current_user and has_pass) else "sign in"
            page = (HTML
                    .replace("{{CURRENT_USER}}", current_user)
                    .replace("{{ACCOUNT_LABEL}}", account_label)
                    ) + LOGIN_MODAL
            body = page.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/api/login":
            length = int(self.headers.get("Content-Length", 0))
            body   = json.loads(self.rfile.read(length))
            username = body.get("username", "").strip()
            password = body.get("password", "").strip()
            if not username or not password:
                self.send_json({"error": "Username and password required."})
                return
            os.environ["KB_COGNITO_USERNAME"] = username
            os.environ["KB_COGNITO_PASSWORD"] = password
            # clear cached JWT so next query mints fresh with new creds
            try:
                from tools.lib import auth_helper
                auth_helper._reset_cache_for_tests()
            except Exception:
                pass
            try:
                from tools.lib import auth_helper
                auth_helper.get_jwt()  # validate creds immediately
                self.send_json({"ok": True, "username": username})
            except Exception as e:
                self.send_json({"error": str(e)})
            return

        if self.path == "/api/coach":
            length = int(self.headers.get("Content-Length", 0))
            body   = json.loads(self.rfile.read(length))

            product   = body.get("product", "")
            audience  = body.get("audience", "")
            fmt       = body.get("format", "sales call")
            challenge = body.get("challenge", "")

            # build targeted queries for each handle
            copy_query  = f"how to pitch {product} to {audience} {fmt} {challenge}".strip()
            coach_query = f"delivery confidence {fmt} {challenge} vocal body language".strip()

            try:
                jwt = get_jwt()

                copy_results  = kb_query(jwt, "copywriting-offers-funnels", copy_query, 4)
                coach_results = kb_query(jwt, "coaching-consulting", coach_query, 4)

                self.send_json({
                    "copywriting": copy_results,
                    "coaching":    coach_results,
                })
            except urllib.error.HTTPError as e:
                err = e.read().decode("utf-8", errors="replace")
                self.send_json({"error": f"HTTP {e.code}: {err[:200]}"})
            except Exception as e:
                self.send_json({"error": str(e)})
        else:
            self.send_response(404)
            self.end_headers()


def main():
    server = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    url    = f"http://localhost:{PORT}"
    print(f"Pitch Coach running at {url}")
    print("Press Ctrl+C to stop.\n")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
