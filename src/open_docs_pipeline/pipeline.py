from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from urllib import robotparser
from xml.etree import ElementTree


class PipelineError(RuntimeError):
    pass


def canonical_url(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), re.sub(r"/{2,}", "/", parts.path) or "/", parts.query, ""))


def digest(value: str | bytes) -> str:
    raw = value.encode() if isinstance(value, str) else value
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in records), encoding="utf-8")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def fetch(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "open-docs-pipeline/0.1 (+https://github.com/naria-cloud/open-docs-pipeline)"})
    with urlopen(request, timeout=30) as response:
        return response.read()


def robots_allowed(url: str, user_agent: str = "open-docs-pipeline") -> bool:
    """Return the site's robots decision; an unreadable robots file fails closed."""
    parts = urlsplit(url)
    robots_url = urlunsplit((parts.scheme, parts.netloc, "/robots.txt", "", ""))
    parser = robotparser.RobotFileParser()
    parser.set_url(robots_url)
    try:
        parser.read()
    except OSError:
        return False
    return parser.can_fetch(user_agent, url)


def sitemap_urls(root_url: str, get: Callable[[str], bytes] = fetch) -> list[str]:
    visited: set[str] = set()
    found: set[str] = set()

    def visit(url: str) -> None:
        url = canonical_url(url)
        if url in visited:
            return
        visited.add(url)
        root = ElementTree.fromstring(get(url))
        tag = root.tag.rsplit("}", 1)[-1]
        locations = [node.text.strip() for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "loc" and node.text]
        if tag == "sitemapindex":
            for location in locations:
                visit(urljoin(url, location))
        elif tag == "urlset":
            found.update(canonical_url(urljoin(url, location)) for location in locations)
        else:
            raise PipelineError(f"unsupported sitemap root: {tag}")

    visit(root_url)
    return sorted(found)


class ArticleExtractor(HTMLParser):
    """Small dependency-free extractor; sites may replace it with an adapter."""
    def __init__(self) -> None:
        super().__init__()
        self._tag: str | None = None
        self._buffer: list[str] = []
        self.parts: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "code"}:
            self._tag, self._buffer = tag, []

    def handle_data(self, data: str) -> None:
        if self._tag:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == self._tag:
            text = " ".join("".join(self._buffer).split())
            if text:
                self.parts.append((tag, text))
            self._tag = None


def extract_sections(html: str, document_id: str) -> tuple[str, list[dict[str, Any]]]:
    parser = ArticleExtractor()
    parser.feed(html)
    title = next((text for tag, text in parser.parts if tag == "h1"), document_id)
    sections: list[dict[str, Any]] = []
    current = "page-title"
    order = 0
    contents: dict[str, list[str]] = {current: []}
    for tag, text in parser.parts:
        if tag.startswith("h"):
            current = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or f"section-{order + 1}"
            contents.setdefault(current, [])
        else:
            contents[current].append(text)
    for anchor, texts in contents.items():
        markdown = "\n\n".join(texts).strip() or title
        order += 1
        section_id = f"{document_id}:{anchor}"
        sections.append({"id": section_id, "documentId": document_id, "anchor": anchor, "order": order, "contentMarkdown": markdown, "contentHash": digest(markdown)})
    return title, sections


def crawl(
    config: dict[str, Any],
    *,
    get: Callable[[str], bytes] = fetch,
    extractor: Callable[[str, str], tuple[str, list[dict[str, Any]]]] = extract_sections,
    robots_check: Callable[[str], bool] = robots_allowed,
) -> Path:
    output = Path(config["output"]).resolve()
    source_name = config["sourceName"]
    urls = sitemap_urls(config["sitemap"], get=get)
    allowed_host = config.get("allowedHost")
    if allowed_host:
        urls = [url for url in urls if urlsplit(url).netloc == allowed_host]
    documents: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for index, url in enumerate(urls):
        try:
            if config.get("respectRobots", True) and not robots_check(url):
                raise PipelineError("robots.txt disallows this URL or could not be read")
            html = get(url).decode("utf-8", errors="replace")
            document_id = f"{source_name}:{digest(url)[7:23]}"
            title, extracted = extractor(html, document_id)
            documents.append({"id": document_id, "source": source_name, "url": url, "title": title, "contentHash": digest("\n".join(item["contentHash"] for item in extracted))})
            sections.extend(extracted)
        except Exception as error:
            errors.append({"url": url, "error": str(error)})
        delay = float(config.get("requestDelaySeconds", 0))
        if delay and index < len(urls) - 1:
            time.sleep(delay)
    release = output / config["datasetVersion"]
    write_jsonl(release / "source/documents.jsonl", sorted(documents, key=lambda item: item["id"]))
    write_jsonl(release / "source/sections.jsonl", sorted(sections, key=lambda item: (item["documentId"], item["order"])))
    write_json(release / "errors.json", errors)
    manifest = {
        "schemaVersion": "1.0",
        "datasetVersion": config["datasetVersion"],
        "sourceName": source_name,
        "sitemap": config["sitemap"],
        "crawler": {"respectRobots": config.get("respectRobots", True)},
        "statistics": {"discoveredUrlCount": len(urls), "documentCount": len(documents), "sectionCount": len(sections), "errorCount": len(errors)},
    }
    write_json(release / "manifest.json", manifest)
    return release


def validate_source(release: Path) -> dict[str, Any]:
    manifest = read_json(release / "manifest.json")
    documents, sections, errors = read_jsonl(release / "source/documents.jsonl"), read_jsonl(release / "source/sections.jsonl"), read_json(release / "errors.json")
    if len({item["id"] for item in documents}) != len(documents):
        raise PipelineError("duplicate document IDs")
    if len({item["id"] for item in sections}) != len(sections):
        raise PipelineError("duplicate section IDs")
    if any(item["documentId"] not in {document["id"] for document in documents} for item in sections):
        raise PipelineError("section references unknown document")
    expected = manifest["statistics"]
    if expected["documentCount"] != len(documents) or expected["sectionCount"] != len(sections) or expected["errorCount"] != len(errors):
        raise PipelineError("manifest counts do not match files")
    if expected["discoveredUrlCount"] != len(documents) + len(errors):
        raise PipelineError("sitemap reconciliation failed")
    return manifest


def plan(release: Path, work: Path, max_documents: int = 10) -> Path:
    manifest = validate_source(release)
    documents, sections = read_jsonl(release / "source/documents.jsonl"), read_jsonl(release / "source/sections.jsonl")
    by_document: dict[str, list[dict[str, Any]]] = {item["id"]: [] for item in documents}
    for section in sections:
        by_document[section["documentId"]].append(section)
    tasks = []
    for number, document in enumerate(sorted(documents, key=lambda item: item["url"]), start=1):
        task_id = f"task-{number:04d}"
        selected = sorted(by_document[document["id"]], key=lambda item: item["order"])
        tasks.append({"taskId": task_id, "documentId": document["id"], "sourceSectionIds": [item["id"] for item in selected], "sourceFingerprint": digest("\n".join(item["contentHash"] for item in selected)), "input": {"document": document, "sections": selected}})
    groups = []
    for start in range(0, len(tasks), max_documents):
        group = tasks[start:start + max_documents]
        group_id = f"G{len(groups) + 1:03d}"
        write_json(work / "groups" / f"{group_id}.json", {"groupId": group_id, "tasks": group})
        groups.append({"groupId": group_id, "taskIds": [item["taskId"] for item in group]})
    plan_data = {"schemaVersion": "1.0", "sourceManifest": manifest, "groups": groups}
    write_json(work / "work-plan.json", plan_data)
    return work / "work-plan.json"


def validate_results(work: Path) -> list[dict[str, Any]]:
    plan_data = read_json(work / "work-plan.json")
    expected = {task["taskId"]: (group["groupId"], task) for group in plan_data["groups"] for task in read_json(work / "groups" / f"{group['groupId']}.json")["tasks"]}
    results: dict[str, dict[str, Any]] = {}
    for path in (work / "results").rglob("*.json") if (work / "results").exists() else []:
        result = read_json(path)
        task_id = result.get("taskId")
        if task_id in results:
            raise PipelineError(f"duplicate result for {task_id}")
        if task_id not in expected or result.get("groupId") != expected[task_id][0]:
            raise PipelineError(f"unknown task or group in {path}")
        if set(result) != {"groupId", "taskId", "sourceSectionIds", "payload"} or not result["payload"]:
            raise PipelineError(f"invalid result envelope: {path}")
        if not set(result["sourceSectionIds"]).issubset(set(expected[task_id][1]["sourceSectionIds"])):
            raise PipelineError(f"source reference outside task: {path}")
        results[task_id] = result
    missing = sorted(set(expected) - set(results))
    if missing:
        raise PipelineError(f"missing results: {', '.join(missing[:5])}")
    return [results[key] for key in sorted(results)]


def merge(release: Path, work: Path, output: Path, version: str) -> Path:
    validate_source(release)
    results = validate_results(work)
    target = output / version
    write_jsonl(target / "source/documents.jsonl", read_jsonl(release / "source/documents.jsonl"))
    write_jsonl(target / "source/sections.jsonl", read_jsonl(release / "source/sections.jsonl"))
    write_jsonl(target / "processed/results.jsonl", results)
    files = [target / "source/documents.jsonl", target / "source/sections.jsonl", target / "processed/results.jsonl"]
    write_json(target / "manifest.json", {
        "schemaVersion": "1.0",
        "datasetVersion": version,
        "sourceRelease": str(release),
        "statistics": {"documentCount": len(read_jsonl(release / "source/documents.jsonl")), "resultCount": len(results)},
        "files": [{"path": str(path.relative_to(target)), "sha256": digest(path.read_bytes())} for path in files],
    })
    return target


def validate_release(release: Path) -> dict[str, Any]:
    """Validate a merged release before it is handed to a publisher."""
    manifest = read_json(release / "manifest.json")
    for item in manifest.get("files", []):
        path = release / item["path"]
        if not path.is_file() or digest(path.read_bytes()) != item["sha256"]:
            raise PipelineError(f"release file checksum failed: {item['path']}")
    if not (release / "processed/results.jsonl").is_file():
        raise PipelineError("merged release has no processed results")
    return manifest


def publish_local(release: Path, destination: Path) -> Path:
    """Publish a validated release to a versioned local directory, then update latest."""
    manifest = validate_release(release)
    versioned = destination / manifest["datasetVersion"]
    if versioned.exists():
        raise PipelineError(f"publication target already exists: {versioned}")
    shutil.copytree(release, versioned)
    latest = destination / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    write_json(latest / "manifest.json", {"datasetVersion": manifest["datasetVersion"], "manifest": manifest})
    return versioned


def publish_s3(release: Path, bucket: str, prefix: str = "", client: Any | None = None) -> str:
    """Optionally publish a validated release with a caller-provided boto3 client.

    boto3 is intentionally imported only here so the core remains dependency-free.
    The latest pointer is written after all immutable versioned files have uploaded.
    """
    manifest = validate_release(release)
    if client is None:
        try:
            import boto3
        except ImportError as error:
            raise PipelineError("S3 publication requires optional dependency boto3") from error
        client = boto3.client("s3")
    root = "/".join(part for part in (prefix.strip("/"), manifest["datasetVersion"]) if part)
    for path in sorted(item for item in release.rglob("*") if item.is_file()):
        key = "/".join(part for part in (root, str(path.relative_to(release))) if part)
        client.upload_file(str(path), bucket, key)
    latest_key = "/".join(part for part in (prefix.strip("/"), "latest/manifest.json") if part)
    latest = json.dumps({"datasetVersion": manifest["datasetVersion"], "manifest": manifest}, ensure_ascii=False).encode()
    client.put_object(Bucket=bucket, Key=latest_key, Body=latest, ContentType="application/json")
    return f"s3://{bucket}/{root}/"
