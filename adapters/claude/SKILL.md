# Open Docs Pipeline for Claude

Use the same Python CLI and portable file contract as the Codex adapter. Before crawl,
agree with the user on sitemap, collection authority, post-processing goal, output
JSON payload, language, quality bar, and publication authority. Compare a small
source sample before a full crawl.

Read one task from `groups/Gxxx.json` at a time; never put the full corpus in
context. Use only that task's `input` document and sections. Write exactly
`groupId`, `taskId`, `sourceSectionIds`, and `payload` to
`results/<groupId>/<taskId>.json`, then let `open-docs validate-results` decide
whether it is acceptable. Merge and publish only after separate validation.

Do not call vendor APIs from the Python core or store credentials in releases.
