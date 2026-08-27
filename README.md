# Open Docs Pipeline

Vendor-neutral workflow for turning a sitemap-backed documentation site into
verifiable Canonical Source files and agent-processed releases.

The Python core never calls an AI model. Agents receive small file bundles and return
JSON results, so the same pipeline works with Codex, Claude, or another agent runner.

```text
sitemap.xml → Canonical Source files → work bundles → agent results → validated merge
```

The pipeline is deliberately split at the model boundary. Python owns crawling,
identity, reconciliation, validation, merging, and publication. An agent owns only
one bounded transformation task at a time. This makes long documentation runs
inspectable and avoids placing an entire corpus into model context.

## Quick start

```bash
python -m venv .venv
.venv/bin/pip install -e .
open-docs crawl --config examples/source.json
open-docs validate-source output/source-v1
open-docs plan output/source-v1 --work output/work-v1
# Give one task in groups/G001.json to an agent at a time.
open-docs validate-results output/work-v1
open-docs merge output/source-v1 --work output/work-v1 --output output --version processed-v1
open-docs validate-release output/processed-v1
open-docs publish-local output/processed-v1 --destination published
# Optional: credentials are resolved by boto3's normal environment/profile chain.
open-docs publish-s3 output/processed-v1 --bucket approved-dataset-bucket --prefix datasets
```

`crawl` supports static HTML documentation exposed by an official sitemap. Add an
extractor adapter plus fixtures before using a site whose article structure differs
from the baseline extractor. It honors `robots.txt` by default; an unavailable or
disallowing robots file is recorded as a crawl error rather than silently bypassed.

`examples/source.json` is a template, not an executable target. Pick a real official
sitemap only after confirming collection authority and the site's crawl policy.

## What is portable and what is configurable

The file contract is stable and model-vendor neutral. Users do not need to invent a
schema before they begin: the agent should learn the intended use, inspect an
authorized small sample, propose the `payload` fields and validation rules in plain
language, and ask for confirmation. `payload` can then hold learning material,
translations, extraction, classification, or another approved task. The core
validates its envelope, coverage, and source references.

| Layer | Responsibility |
| --- | --- |
| Python core | sitemap crawl, static HTML extraction, canonical JSONL, reconciliation, task grouping, validation, merge, local publish |
| Agent adapter | read one task bundle, apply the user-approved transformation, emit one result envelope |
| User | source authorization, target schema, language/quality rules, provider selection, any remote publication authority |

The built-in extractor is intentionally conservative and dependency-free. Integrate a
site-specific extractor programmatically through `crawl(..., extractor=...)`, add
fixtures and tests, then compare source pages to the stored sections before a full run.

## Contracts

- Canonical Source: `source/documents.jsonl`, `source/sections.jsonl`, `errors.json`
- Work: `work-plan.json`, `groups/Gxxx.json`
- Result envelope: `groupId`, `taskId`, `sourceSectionIds`, `payload`

The validator rejects stale/missing/duplicate tasks and source references outside the
task bundle. It also checks release file checksums before local publication. Result
envelopes are formally described in
[schemas/result-envelope.schema.json](schemas/result-envelope.schema.json).

Results must be saved as `work/results/<groupId>/<taskId>.json`. A valid minimal
result is:

```json
{
  "groupId": "G001",
  "taskId": "task-0001",
  "sourceSectionIds": ["example:abc:introduction"],
  "payload": {"summary": "User-defined transformed content"}
}
```

Keep crawls, agent results, credentials, and release data out of Git. The included
publishers are intentionally versioned and the local publisher refuses to overwrite a
release. S3 support is optional (`pip install boto3`); it uploads immutable versioned
files before atomically advancing the `latest/manifest.json` pointer.

See [the Codex adapter](adapters/codex/open-docs-pipeline/SKILL.md) or
[the Claude adapter](adapters/claude/SKILL.md).
