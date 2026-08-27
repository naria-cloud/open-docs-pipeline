# Open Docs Pipeline for Claude

Use the same Python CLI and portable file contract as the Codex adapter. Begin by
discovering requirements; do not ask the user to manually design every data field.
Ask about the intended use, source scope and collection authority, language, quality
bar, and publication authority. Use an authorized small source sample to propose an
output payload with field meanings, provenance, examples, and validation rules in
plain language, then obtain confirmation before a full crawl. Compare a small source
sample before a full crawl.

Read one task from `groups/Gxxx.json` at a time; never put the full corpus in
context. Use only that task's `input` document and sections. Write exactly
`groupId`, `taskId`, `sourceSectionIds`, and `payload` to
`results/<groupId>/<taskId>.json`, then let `open-docs validate-results` decide
whether it is acceptable. Merge and publish only after separate validation.

Do not call vendor APIs from the Python core or store credentials in releases.
