#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from social_hub import core, server  # noqa: E402


def emit(payload: object, as_json: bool) -> int:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    print(payload)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="social-hub", description="Local social operations CLI service")
    parser.add_argument("--data-dir", help="Override SOCIAL_HUB_DATA_DIR")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor")
    sub.add_parser("list")
    ids = sub.add_parser("ids")
    ids.add_argument("--json", action="store_true")
    snapshot = sub.add_parser("snapshot")
    snapshot.add_argument("--json", action="store_true")
    review = sub.add_parser("review")
    review.add_argument("--json", action="store_true")
    note = sub.add_parser("note")
    note.add_argument("--kind", choices=sorted(core.NOTE_KINDS), default="idea")
    note.add_argument("--text", required=True)
    decide = sub.add_parser("decide")
    decide.add_argument("id")
    decide.add_argument("decision", choices=["approve", "reject"])
    jobs = sub.add_parser("publish-jobs")
    jobs.add_argument("--json", action="store_true")
    publish = sub.add_parser("publish")
    publish.add_argument("job_id")
    draft = sub.add_parser("draft")
    draft.add_argument("path")
    draft.add_argument("--json", action="store_true")
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int)

    args = parser.parse_args(argv)
    root = Path(args.data_dir).expanduser().resolve() if args.data_dir else core.data_dir()

    if args.command == "doctor":
        result = core.doctor(root)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1
    if args.command == "list":
        config = core.load_config(root)
        return emit({"dataDir": str(root), "providers": config.get("providers", {})}, True)
    if args.command == "ids":
        return emit(core.identities(root, core.load_config(root)), args.json)
    if args.command == "snapshot":
        return emit(core.snapshot(root), args.json)
    if args.command == "review":
        return emit({"items": core.review_items(root, core.load_config(root))}, args.json)
    if args.command == "note":
        path = core.append_note(root, args.kind, args.text)
        return emit({"ok": True, "path": str(path)}, True)
    if args.command == "decide":
        result = core.run_provider(root, "review_decide", {"id": args.id, "decision": args.decision})
        evidence = core.decision_evidence(root, core.load_config(root), args.id, args.decision)
        print(
            json.dumps(
                {
                    "ok": evidence["ok"],
                    "outcome": evidence["outcome"],
                    "exitCode": result.returncode,
                    "output": result.stdout + result.stderr,
                    "items": [evidence],
                    "summary": evidence["summary"],
                    "publicUrl": evidence.get("publicUrl", ""),
                },
                ensure_ascii=False,
            )
        )
        return 0 if evidence["ok"] else 1
    if args.command == "publish-jobs":
        return emit(core.publish_jobs(root, core.load_config(root)), args.json)
    if args.command == "publish":
        result = core.run_provider(root, "juejin_publish", {"job_id": args.job_id})
        evidence = core.publish_evidence(root, core.load_config(root), args.job_id, result.stdout)
        print(
            json.dumps(
                {
                    **evidence,
                    "exitCode": result.returncode,
                    "output": result.stdout + result.stderr,
                },
                ensure_ascii=False,
            )
        )
        return 0 if evidence["ok"] else 1
    if args.command == "draft":
        return emit(core.draft(root, args.path, core.load_config(root)), args.json)
    if args.command == "serve":
        server.serve(port=args.port)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
