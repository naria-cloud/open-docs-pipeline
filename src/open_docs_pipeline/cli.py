from __future__ import annotations
import argparse
from pathlib import Path
from .pipeline import crawl, merge, plan, publish_local, publish_s3, read_json, validate_release, validate_results, validate_source

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="open-docs")
    subs = parser.add_subparsers(dest="command", required=True)
    for name in ("crawl", "validate-source", "plan", "validate-results", "merge", "validate-release", "publish-local", "publish-s3"):
        subs.add_parser(name)
    args, rest = parser.parse_known_args(argv)
    p = argparse.ArgumentParser()
    if args.command == "crawl":
        p.add_argument("--config", type=Path, required=True); a = p.parse_args(rest); print(crawl(read_json(a.config))); return 0
    if args.command == "validate-source":
        p.add_argument("release", type=Path); a = p.parse_args(rest); print(validate_source(a.release)["statistics"]); return 0
    if args.command == "plan":
        p.add_argument("release", type=Path); p.add_argument("--work", type=Path, required=True); p.add_argument("--max-documents", type=int, default=10); a = p.parse_args(rest); print(plan(a.release, a.work, a.max_documents)); return 0
    if args.command == "validate-results":
        p.add_argument("work", type=Path); a = p.parse_args(rest); print(f"valid: {len(validate_results(a.work))} results"); return 0
    if args.command == "validate-release":
        p.add_argument("release", type=Path); a = p.parse_args(rest); print(validate_release(a.release)["statistics"]); return 0
    if args.command == "publish-local":
        p.add_argument("release", type=Path); p.add_argument("--destination", type=Path, required=True); a = p.parse_args(rest); print(publish_local(a.release, a.destination)); return 0
    if args.command == "publish-s3":
        p.add_argument("release", type=Path); p.add_argument("--bucket", required=True); p.add_argument("--prefix", default=""); a = p.parse_args(rest); print(publish_s3(a.release, a.bucket, a.prefix)); return 0
    p.add_argument("release", type=Path); p.add_argument("--work", type=Path, required=True); p.add_argument("--output", type=Path, required=True); p.add_argument("--version", required=True); a = p.parse_args(rest); print(merge(a.release, a.work, a.output, a.version)); return 0

if __name__ == "__main__":
    raise SystemExit(main())
