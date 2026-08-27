# Security policy

Do not commit credentials, cookies, private documentation, or generated crawl and
release data. The core makes no model-provider calls and has no credential fields.

Only crawl sources you are authorized to collect. `crawl` respects `robots.txt` by
default and records rejected URLs in `errors.json`. Review the source's terms and
request rate before beginning a run.

Publishing is intentionally separate from crawling and merging. Use it only after
the release validator passes and the destination has been approved.
