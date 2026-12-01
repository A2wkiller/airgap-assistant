"""Web app: FastAPI SPA for the Airgap Assistant.

Multi-user: every browser gets its own session cookie and its own data
directory under <data_dir>/sessions/<id>/. One visitor can never see,
search or clear another visitor's documents.
"""
from __future__ import annotations

import re
import secrets
from pathlib import Path

from fastapi import FastAPI, Request, Response, UploadFile
from fastapi.responses import HTMLResponse

from .chat import Assistant

SESSION_COOKIE = "airgap_session"


def _session_id(request: Request, response: Response) -> str:
    sid = request.cookies.get(SESSION_COOKIE, "")
    if not re.fullmatch(r"[0-9a-f]{32}", sid or ""):
        sid = secrets.token_hex(16)
        response.set_cookie(SESSION_COOKIE, sid, httponly=True, samesite="lax")
    return sid

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Airgap Assistant</title><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#0b1120;--panel:#131c33;--panel2:#0f1729;--line:#24304d;--txt:#e5e9f2;--dim:#8b96b0;
--accent:#0ea5e9;--good:#22c55e}
*{box-sizing:border-box}
body{margin:0;font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--txt)}
.layout{display:flex;min-height:100vh}
aside{width:250px;background:var(--panel2);border-right:1px solid var(--line);padding:1.2rem 1rem;position:sticky;top:0;height:100vh;display:flex;flex-direction:column}
.logo{font-weight:800;font-size:1.05rem}.logo span{color:var(--accent)}
.tag{color:var(--dim);font-size:.75rem;margin:.2rem 0 1.4rem}
label{display:block;font-size:.72rem;color:var(--dim);margin:1rem 0 .35rem;text-transform:uppercase;letter-spacing:.5px}
.doc{font-size:.83rem;color:var(--txt);background:var(--panel);border:1px solid var(--line);border-radius:3px;padding:.45rem .6rem;margin-bottom:.35rem;word-break:break-all}
.up{margin-top:.4rem}
.up input{font-size:.75rem;color:var(--dim);width:100%}
.offline{margin-top:auto;background:rgba(34,197,94,.12);border:1px solid rgba(34,197,94,.4);color:var(--good);
border-radius:4px;padding:.6rem .8rem;font-size:.78rem;font-weight:600;line-height:1.4}
main{flex:1;display:flex;flex-direction:column;max-width:860px;padding:1.4rem 2rem}
h1{font-size:1.25rem;margin:.1rem 0 1rem}
#chat{flex:1;background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:1.1rem;overflow-y:auto;min-height:420px;max-height:62vh}
.msg{margin:.55rem 0;padding:.65rem .95rem;border-radius:4px;max-width:88%;white-space:pre-wrap;font-size:.92rem;line-height:1.45}
.q{background:#1e3a5f;margin-left:auto;border:1px solid #2b4d77}
.a{background:var(--panel2);border:1px solid var(--line)}
.src{display:inline-block;font-size:.7rem;color:var(--accent);background:rgba(14,165,233,.12);border-radius:4px;padding:.15rem .55rem;margin:.4rem .25rem 0 0}
.meta{font-size:.68rem;color:var(--dim);margin-top:.35rem}
form{display:flex;gap:.5rem;margin-top:.9rem}
input[type=text]{flex:1;padding:.7rem .9rem;border:1px solid var(--line);border-radius:4px;background:var(--panel2);color:var(--txt);font-size:.95rem}
button{padding:.7rem 1.4rem;border:0;border-radius:4px;background:var(--accent);color:#fff;font-size:.95rem;font-weight:600;cursor:pointer}
.hint{color:var(--dim);font-size:.8rem;text-align:center;margin-top:2.5rem;line-height:1.7}
body{-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
</style></head><body>
<div class="layout">
<aside>
  <div class="logo">Airgap<span>Assistant</span></div>
  <div class="tag">Private answers from your documents</div>
  <label>Documents</label>
  <div id="docs"></div>
  <div class="up"><input type="file" id="file">
  <div style="font-size:.72rem;color:var(--dim);margin-top:.4rem">.txt / .md only, max 2 MB. Documents stay on the machine running this app, in your own private session - never uploaded anywhere else.</div>
  <button id="clearbtn" style="margin-top:.6rem;font-size:.72rem;padding:.35rem .7rem;background:none;border:1px solid var(--line);color:var(--dim);border-radius:3px;cursor:pointer">Clear all data</button></div>
  <div class="offline">100% offline<br><span style="font-weight:400">The air-gap guard blocks every outbound connection while the assistant works. Audit log is local.</span></div>
</aside>
<main>
  <h1>Ask your documents</h1>
  <div id="chat"><div class="hint" id="hint">Ask anything about the documents on the left.<br>Answers cite the exact file they came from.</div></div>
  <form id="f"><input type="text" id="q" placeholder="e.g. how many days to return a product?" autofocus><button>Ask</button></form>
</main></div>
<script>
const $ = s => document.querySelector(s);
async function refreshDocs(){
  const s = await (await fetch('/api/stats')).json();
  $('#docs').innerHTML = s.sources.map(x=>`<div class="doc">${x}</div>`).join('') || '<div class="doc" style="color:var(--dim)">No documents yet</div>';
}
function add(cls, text, sources, meta){
  $('#hint') && $('#hint').remove();
  const d = document.createElement('div'); d.className = 'msg ' + cls; d.textContent = text;
  if(sources && sources.length) sources.forEach(s=>{ const b=document.createElement('span'); b.className='src'; b.textContent=s; d.appendChild(b); });
  if(meta){ const m=document.createElement('div'); m.className='meta'; m.textContent=meta; d.appendChild(m); }
  $('#chat').appendChild(d); d.scrollIntoView();
}
$('#f').onsubmit = async e => {
  e.preventDefault();
  const q = $('#q'); const text = q.value.trim(); if(!text) return;
  add('q', text); q.value = '';
  const j = await (await fetch('/api/ask', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({question: text})})).json();
  add('a', j.answer, j.sources, 'backend: ' + j.backend + ' - offline: ' + j.offline);
};
$('#file').onchange = async e => {
  const f = e.target.files[0]; if(!f) return;
  const fd = new FormData(); fd.append('file', f);
  const r = await fetch('/api/ingest', {method:'POST', body: fd});
  const j = await r.json();
  if(!r.ok){ add('a', 'Could not add "' + f.name + '": ' + (j.detail || 'error'), [], null); return; }
  add('a', 'Learned "' + f.name + '" (' + j.passages + ' passages).', [], null);
  refreshDocs();
};
$('#clearbtn').onclick = async () => {
  if(!confirm('Delete all documents and the audit log from this machine?')) return;
  await fetch('/api/clear', {method:'POST'});
  add('a', 'All local data deleted.', [], null);
  refreshDocs();
};
refreshDocs();
if(new URLSearchParams(location.search).get('demo')){
  setTimeout(()=>{ $('#q').value = 'how many days do I have to return a product?'; $('#f').requestSubmit(); }, 300);
}
</script></body></html>"""


def make_app(data_dir: str) -> FastAPI:
    app = FastAPI(title="Airgap Assistant")
    base = Path(data_dir)
    assistants: dict[str, Assistant] = {}

    def assistant_for(request: Request, response: Response) -> Assistant:
        sid = _session_id(request, response)
        if sid not in assistants:
            d = base / "sessions" / sid
            d.mkdir(parents=True, exist_ok=True)
            assistants[sid] = Assistant(d)
        return assistants[sid]

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request, response: Response) -> str:
        _session_id(request, response)
        return PAGE

    @app.post("/api/ask")
    def ask(payload: dict, request: Request, response: Response) -> dict:
        return assistant_for(request, response).ask(payload.get("question", ""))

    ALLOWED = {".txt", ".md", ".markdown"}
    MAX_BYTES = 2 * 1024 * 1024

    @app.post("/api/ingest")
    async def ingest(file: UploadFile, request: Request, response: Response):
        assistant = assistant_for(request, response)
        from fastapi.responses import JSONResponse
        name = file.filename or "upload"
        ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in ALLOWED:
            return JSONResponse({"detail": f"unsupported file type {ext or '(none)'}: upload .txt or .md"}, status_code=400)
        raw = await file.read()
        if len(raw) > MAX_BYTES:
            return JSONResponse({"detail": f"file too large ({len(raw)//1024} KB, max 2048 KB)"}, status_code=400)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return JSONResponse({"detail": "file is not valid UTF-8 text"}, status_code=400)
        n = assistant.store.ingest_text(name, text)
        return {"passages": n}

    @app.post("/api/clear")
    def clear(request: Request, response: Response) -> dict:
        """Delete this session's documents, audit log and guard log. Irreversible."""
        import os
        assistant = assistant_for(request, response)
        removed = 0
        for fname in ("index.json", "audit.db", "guard.log"):
            path = assistant.data_dir / fname
            if path.exists():
                os.remove(path)
                removed += 1
        assistant.store.docs = []
        assistant.store._rebuild()
        return {"cleared": removed}

    @app.get("/api/stats")
    def stats(request: Request, response: Response) -> dict:
        return assistant_for(request, response).store.stats()

    @app.get("/api/audit")
    def audit(request: Request, response: Response) -> list[dict]:
        return assistant_for(request, response).audit_log()

    return app


import os
from pathlib import Path

app = make_app(os.environ.get("AIRGAP_DATA_DIR", str(Path.home() / ".airgap")))
