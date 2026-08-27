# Portable file contract

The model runner is replaceable. It receives `groups/Gxxx.json`, selects one task,
and writes `{groupId, taskId, sourceSectionIds, payload}` to
`results/<groupId>/<taskId>.json`.

`payload` is user-defined but must be a non-empty object. Every source section ID in
`sourceSectionIds` must belong to that task. The Python validator and merger own all
identity, coverage, duplicate detection, and release decisions. See the repository's
`schemas/result-envelope.schema.json` for the machine-readable envelope.
