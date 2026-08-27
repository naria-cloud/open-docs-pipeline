---
name: open-docs-pipeline
description: Crawl sitemap-backed official documentation into file-based Canonical Source, then coordinate bounded agent post-processing and validated merge.
license: MIT
---

# Open Docs Pipeline

Use this skill for official documentation or other sitemap-backed static sites when
the user needs a verifiable local corpus and optional agent post-processing. Do not
put the entire crawl into context.

1. Start with requirements discovery. Do not make the user design a JSON schema or
   enumerate every field. Ask about their goal, intended consumer, source scope,
   target language, quality bar, and publication authority. From those answers and a
   permitted small source sample, propose the Canonical Source and result payload
   shapes in plain language, explain why each field is needed, and ask for
   confirmation before a full crawl or transformation run. Read
   [requirements discovery](references/requirements-discovery.md) when the user's
   desired output is incomplete or unspecified.
2. Inspect a small sample and compare it with the live source before a full crawl.
   The default extractor handles basic static HTML only. Add a source-specific
   extractor and fixtures if source fidelity is insufficient.
3. Give a subagent one task from `groups/Gxxx.json` at a time. It may use only that
   task's `input` bundle, preserves the source IDs it used, and writes exactly one
   result envelope under `results/<groupId>/<taskId>.json`.
4. Independently run result validation. Repair only the failed task; retain rejected
   artifacts outside `results/` so they cannot be accidentally merged.
5. Merge only after every task passes. Validate the merged release before separate,
   explicitly authorized publication.

The core never contains vendor API calls, provider credentials, or user-specific
prompts. Keep provider execution configuration outside releases.

For the complete portable file contract, read [the adapter reference](references/file-contract.md).
