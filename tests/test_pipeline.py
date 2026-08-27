import tempfile
import unittest
from pathlib import Path
from open_docs_pipeline.pipeline import (
    PipelineError,
    crawl,
    extract_sections,
    merge,
    plan,
    publish_local,
    publish_s3,
    read_json,
    validate_release,
    validate_results,
    write_json,
    write_jsonl,
)


class PipelineTest(unittest.TestCase):
    def test_plan_results_and_merge_are_file_based(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw); release = root / "source"
            write_jsonl(release / "source/documents.jsonl", [{"id":"doc-1","url":"https://example/a","title":"A","contentHash":"sha256:x"}])
            write_jsonl(release / "source/sections.jsonl", [{"id":"doc-1:top","documentId":"doc-1","anchor":"top","order":1,"contentMarkdown":"English source","contentHash":"sha256:y"}])
            write_json(release / "errors.json", [])
            write_json(release / "manifest.json", {"statistics":{"discoveredUrlCount":1,"documentCount":1,"sectionCount":1,"errorCount":0}})
            work = root / "work"; plan(release, work)
            task = __import__("json").loads((work / "groups/G001.json").read_text())["tasks"][0]
            write_json(work / "results/G001/task-0001.json", {"groupId":"G001","taskId":"task-0001","sourceSectionIds":task["sourceSectionIds"],"payload":{"summary":"processed"}})
            self.assertEqual(len(validate_results(work)), 1)
            merged = merge(release, work, root, "merged")
            self.assertTrue((merged / "processed/results.jsonl").exists())
            self.assertEqual(validate_release(merged)["statistics"]["resultCount"], 1)
            self.assertTrue((publish_local(merged, root / "published") / "manifest.json").is_file())

            class FakeS3:
                def __init__(self): self.uploaded, self.latest = [], None
                def upload_file(self, filename, bucket, key): self.uploaded.append((bucket, key, Path(filename).is_file()))
                def put_object(self, **kwargs): self.latest = kwargs
            fake = FakeS3()
            self.assertEqual(publish_s3(merged, "docs-bucket", "datasets", fake), "s3://docs-bucket/datasets/merged/")
            self.assertTrue(fake.uploaded)
            self.assertEqual(fake.latest["Key"], "datasets/latest/manifest.json")

    def test_missing_or_out_of_scope_result_is_rejected(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw); release = root / "source"
            write_jsonl(release / "source/documents.jsonl", [{"id":"doc-1","url":"https://example/a","title":"A","contentHash":"sha256:x"}])
            write_jsonl(release / "source/sections.jsonl", [{"id":"doc-1:top","documentId":"doc-1","anchor":"top","order":1,"contentMarkdown":"English source","contentHash":"sha256:y"}])
            write_json(release / "errors.json", [])
            write_json(release / "manifest.json", {"statistics":{"discoveredUrlCount":1,"documentCount":1,"sectionCount":1,"errorCount":0}})
            work = root / "work"; plan(release, work)
            with self.assertRaises(PipelineError):
                validate_results(work)
            write_json(work / "results/G001/task-0001.json", {"groupId":"G001","taskId":"task-0001","sourceSectionIds":["not-in-task"],"payload":{"summary":"bad"}})
            with self.assertRaises(PipelineError):
                validate_results(work)

    def test_crawl_parses_a_nested_sitemap_without_network_or_model(self):
        sitemap_index = b'<?xml version="1.0"?><sitemapindex><sitemap><loc>https://docs.example/sitemap-1.xml</loc></sitemap></sitemapindex>'
        sitemap = b'<?xml version="1.0"?><urlset><url><loc>https://docs.example/guide.html</loc></url></urlset>'
        page = b'<html><article><h1>Guide</h1><p>Start here.</p><h2>Setup</h2><p>Install it.</p></article></html>'
        values = {"https://docs.example/root.xml": sitemap_index, "https://docs.example/sitemap-1.xml": sitemap, "https://docs.example/guide.html": page}
        with tempfile.TemporaryDirectory() as raw:
            release = crawl({"output": raw, "sourceName": "example", "sitemap": "https://docs.example/root.xml", "datasetVersion": "v1"}, get=values.__getitem__, robots_check=lambda _: True)
            self.assertEqual(read_json(release / "manifest.json")["statistics"]["documentCount"], 1)
            self.assertEqual(len((release / "source/sections.jsonl").read_text().splitlines()), 3)

    def test_extractor_preserves_heading_flow(self):
        title, sections = extract_sections("<h1>One</h1><p>Opening</p><h2>Two</h2><p>Details</p>", "doc")
        self.assertEqual(title, "One")
        self.assertEqual([item["anchor"] for item in sections], ["page-title", "one", "two"])
