# Requirements discovery

Users do not need to know the data model before using this skill. The agent owns the
translation from a human goal into a proposed file contract.

Before a full run, obtain or confirm only the decisions that materially change the
result:

- official sitemap or source boundary, plus collection authority;
- who or what will consume the data and what they need to do with it;
- desired transformation, language, and fidelity/quality constraints;
- whether the result is local-only or may be published.

If the user cannot name fields, ask about the intended use instead. Inspect one
authorized representative page, then propose a small schema with field names,
meanings, examples, provenance fields, and validation rules. Explain it in the
user's language and request confirmation or correction. For example, a learning
dataset usually needs source URL/section IDs, title, language, structured teaching
content, and source provenance; a search index may instead need chunk text, URL,
heading path, and stable hashes.

Do not treat an unconfirmed proposal as permission to publish, invent domain facts,
or lock the user into a schema. Keep the portable result envelope fixed, but make its
`payload` match the approved use case.
