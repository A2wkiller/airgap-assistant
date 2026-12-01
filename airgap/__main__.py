"""CLI: python -m airgap ingest|ask|stats|audit|serve"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .chat import Assistant

DATA_DIR = Path.home() / ".airgap"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="airgap")
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ingest = sub.add_parser("ingest", help="add a document (.txt/.md) to the brain")
    p_ingest.add_argument("path")

    p_ask = sub.add_parser("ask", help="ask a question")
    p_ask.add_argument("question")

    sub.add_parser("stats", help="what the assistant knows")
    sub.add_parser("audit", help="show the audit log")
    sub.add_parser("serve", help="run the web UI (needs fastapi + uvicorn)")

    args = parser.parse_args(argv)

    if args.cmd == "serve":
        import uvicorn
        from .server import make_app
        uvicorn.run(make_app(args.data_dir), host="127.0.0.1", port=8787)
        return 0

    assistant = Assistant(args.data_dir)

    if args.cmd == "ingest":
        n = assistant.ingest(args.path)
        print(f"ingested {args.path}: {n} passages (offline, local only)")
    elif args.cmd == "ask":
        result = assistant.ask(args.question)
        print(result["answer"])
        print()
        print(f"-- sources: {', '.join(result['sources']) or 'none'} "
              f"| backend: {result['backend']} | offline: {result['offline']}")
    elif args.cmd == "stats":
        s = assistant.store.stats()
        print(f"{s['passages']} passages from {s['source_count']} documents:")
        for src in s["sources"]:
            print(f"  - {src}")
    elif args.cmd == "audit":
        for row in assistant.audit_log():
            print(f"[{row['kind']}] {row['question'][:60]} -> {row['answer'][:60]} ({row['backend']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
