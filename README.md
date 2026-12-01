# Airgap Assistant

**A private AI assistant for small businesses. Fully offline: no data ever leaves the building.**

Upload your business documents (policies, price lists, HR manuals) and your
team asks questions in plain English. Answers come with citations to your own
documents. Everything runs on one machine inside your office; an executable
air-gap guard blocks any outbound network call while the assistant works.

## Why

Cloud AI tools send your business data to someone else's servers. For many
small businesses (clinics, law firms, manufacturers, shops) that is a
dealbreaker. Airgap Assistant gives them an AI that never phones home:

- **Executable offline guarantee** - a socket-level guard raises on any
  outbound connection during ingest and Q&A. Loopback only. Breach attempts
  are written to the audit log.
- **Answers cite your documents** - every answer names the file and part it
  came from, so staff can verify instead of trusting the machine.
- **Full audit trail** - every question, answer and ingestion is logged in a
  local SQLite database.
- **Runs on any CPU** - the default backend needs no GPU and no model
  download. If the business runs a local model server (Ollama with llama3.2 /
  qwen2.5), answers upgrade to generated text over the same retrieval, still
  fully local.

## Quick start

```bash
# ingest your documents
python -m airgap ingest sample_docs/return-policy.md
python -m airgap ingest sample_docs/price-list.md
python -m airgap ingest sample_docs/hr-policy.md

# ask
python -m airgap ask "how many days to return a product?"
python -m airgap ask "price of the mechanical keyboard"
python -m airgap ask "how much paid leave do employees get?"

# inspect
python -m airgap stats
python -m airgap audit
```

## Web UI

```bash
pip install -r requirements.txt
python -m airgap serve
# open http://127.0.0.1:8787
```

Chat, upload documents from the browser, see sources under every answer.

## With a local model (optional)

```bash
ollama serve && ollama pull llama3.2
python -m airgap ask "summarize the return policy"
```

The assistant detects the local model server on 127.0.0.1:11434 and uses it;
otherwise it falls back to the built-in extractive backend. Either way the
air-gap guard is on.

## How it works

- `guard.py` - the air-gap guard: patches outbound sockets, blocks anything
  that is not loopback, logs breach attempts.
- `store.py` - document chunking + TF-IDF retrieval in pure stdlib, persisted
  as JSON. Back up the whole brain by copying one directory.
- `llm.py` - answer backends: extractive (default) or a local Ollama server.
- `chat.py` - the assistant: every ingest and question runs inside the guard;
  everything is audited.
- `server.py` - FastAPI web UI, bound to loopback only.

## Tests

```bash
pip install pytest
pytest
```
