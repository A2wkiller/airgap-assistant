"""Web UI: a chat page, document upload, sources and audit. Loopback only."""
from __future__ import annotations

from fastapi import FastAPI, UploadFile
from fastapi.responses import HTMLResponse

from .chat import Assistant

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Airgap Assistant</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
 body{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f3f4f6}
 header{background:#111827;color:#fff;padding:.8rem 1.2rem;display:flex;justify-content:space-between;align-items:center}
 .badge{background:#16a34a;color:#fff;border-radius:999px;padding:.2rem .7rem;font-size:.8rem;font-weight:600}
 main{max-width:760px;margin:1.5rem auto;padding:0 1rem}
 #chat{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:1rem;min-height:300px}
 .msg{margin:.6rem 0;padding:.6rem .9rem;border-radius:10px;max-width:90%;white-space:pre-wrap}
 .q{background:#dbeafe;margin-left:auto}
 .a{background:#f9fafb;border:1px solid #e5e7eb}
 .src{font-size:.75rem;color:#6b7280;margin-top:.3rem}
 form{display:flex;gap:.5rem;margin-top:.8rem}
 input[type=text]{flex:1;padding:.6rem;border:1px solid #d1d5db;border-radius:8px;font-size:1rem}
 button{padding:.6rem 1rem;border:0;border-radius:8px;background:#111827;color:#fff;font-size:1rem;cursor:pointer}
 #upload{margin-top:1rem;font-size:.9rem;color:#374151}
</style></head><body>
<header><b>Airgap Assistant</b><span class="badge">100% offline - no data leaves this machine</span></header>
<main>
 <div id="chat"></div>
 <form id="f"><input type="text" id="q" placeholder="Ask about your business documents..." autofocus><button>Ask</button></form>
 <div id="upload">Add a document: <input type="file" id="file"></div>
</main>
<script>
const chat = document.getElementById('chat');
function add(cls, text, src){
  const d = document.createElement('div'); d.className = 'msg ' + cls; d.textContent = text;
  if(src){ const s = document.createElement('div'); s.className='src'; s.textContent = src; d.appendChild(s); }
  chat.appendChild(d); d.scrollIntoView();
}
document.getElementById('f').onsubmit = async (e) => {
  e.preventDefault();
  const q = document.getElementById('q'); const text = q.value.trim(); if(!text) return;
  add('q', text); q.value = '';
  const r = await fetch('/api/ask', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({question: text})});
  const j = await r.json();
  add('a', j.answer, 'sources: ' + (j.sources.join(', ') || 'none') + ' | backend: ' + j.backend);
};
document.getElementById('file').onchange = async (e) => {
  const f = e.target.files[0]; if(!f) return;
  const fd = new FormData(); fd.append('file', f);
  const r = await fetch('/api/ingest', {method:'POST', body: fd});
  const j = await r.json();
  add('a', 'Added "' + f.name + '": ' + j.passages + ' passages learned.');
};
</script></body></html>"""


def make_app(data_dir: str) -> FastAPI:
    app = FastAPI(title="Airgap Assistant")
    assistant = Assistant(data_dir)

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return PAGE

    @app.post("/api/ask")
    def ask(payload: dict) -> dict:
        return assistant.ask(payload.get("question", ""))

    @app.post("/api/ingest")
    async def ingest(file: UploadFile) -> dict:
        text = (await file.read()).decode("utf-8")
        n = assistant.store.ingest_text(file.filename or "upload", text)
        return {"passages": n}

    @app.get("/api/stats")
    def stats() -> dict:
        return assistant.store.stats()

    @app.get("/api/audit")
    def audit() -> list[dict]:
        return assistant.audit_log()

    return app
