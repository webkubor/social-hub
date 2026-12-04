import json
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from social_hub import core


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        (self.root / "content" / "example" / "drafts").mkdir(parents=True)
        (self.root / "content" / "inbox").mkdir(parents=True)
        (self.root / "data" / "review").mkdir()
        (self.root / "data" / "accounts.json").write_text(
            json.dumps(
                {
                    "strategy": {"core": "Example"},
                    "accounts": [{"name": "Demo", "platform": "example", "fans": 7}],
                }
            ),
            encoding="utf-8",
        )
        (self.root / "content" / "example" / "drafts" / "2026-01-02-post.md").write_text("# Demo post\n", encoding="utf-8")
        (self.root / "data" / "review" / "review.json").write_text(
            json.dumps({"items": [{"id": 1, "status": "待审", "text": "Review"}]}),
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_snapshot_reads_private_data_directory(self):
        result = core.snapshot(self.root, datetime(2026, 1, 2, tzinfo=timezone.utc))
        self.assertEqual("Example", result["strategy"])
        self.assertEqual(1, len(result["accounts"]))
        self.assertEqual(1, result["drafts"]["total"])
        self.assertEqual([], result["warnings"])

    def test_note_and_review(self):
        path = core.append_note(self.root, "idea", "New idea", datetime(2026, 1, 2, tzinfo=timezone.utc))
        self.assertIn("[idea] New idea", path.read_text(encoding="utf-8"))
        self.assertEqual(1, len(core.review_items(self.root, core.load_config(self.root))))

    def test_draft_rejects_path_escape(self):
        with self.assertRaises(ValueError):
            core.draft(self.root, "../secret.md", core.load_config(self.root))

    def test_draft_accepts_content_prefix(self):
        result = core.draft(self.root, "content/example/drafts/2026-01-02-post.md", core.load_config(self.root))
        self.assertEqual("Demo post", result["title"])

    def test_publish_jobs_reads_database(self):
        database = self.root / "data" / "social_hub.db"
        with sqlite3.connect(database) as connection:
            connection.execute(
                "CREATE TABLE publish_jobs (id TEXT, title TEXT, status TEXT, public_url TEXT, abstract TEXT, tags TEXT, updated_at TEXT)"
            )
            connection.execute("INSERT INTO publish_jobs VALUES ('1','Title','queued','','','','now')")
        result = core.publish_jobs(self.root, core.load_config(self.root))
        self.assertTrue(result["ok"])
        self.assertEqual("Title", result["jobs"][0]["title"])

    def test_decision_evidence_requires_ledger_match(self):
        config = core.load_config(self.root)
        review = self.root / "data" / "review" / "review.json"
        review.write_text(
            json.dumps({"items": [{"id": 1, "status": "published", "text": "Review", "publishedUrl": "https://example.invalid/1"}]}),
            encoding="utf-8",
        )
        self.assertFalse(core.decision_evidence(self.root, config, "1", "approve")["ok"])
        (self.root / "data" / "review" / "replies.jsonl").write_text(
            json.dumps({"queueId": 1, "replyText": "Review", "replyUrl": "https://example.invalid/1"}) + "\n",
            encoding="utf-8",
        )
        evidence = core.decision_evidence(self.root, config, "1", "approve")
        self.assertTrue(evidence["ok"])
        self.assertEqual("publisher_reported", evidence["outcome"])

    def test_publish_evidence_requires_public_url(self):
        database = self.root / "data" / "social_hub.db"
        with sqlite3.connect(database) as connection:
            connection.execute(
                "CREATE TABLE publish_jobs (id TEXT, title TEXT, status TEXT, public_url TEXT, abstract TEXT, tags TEXT, updated_at TEXT)"
            )
            connection.execute("INSERT INTO publish_jobs VALUES ('1','Title','published','https://example.invalid/1','','','now')")
        evidence = core.publish_evidence(self.root, core.load_config(self.root), "1", '{"status":"published"}')
        self.assertTrue(evidence["ok"])
        self.assertEqual("published", evidence["outcome"])

    def test_default_data_dir_is_outside_repository(self):
        previous = os.environ.pop("SOCIAL_HUB_DATA_DIR", None)
        try:
            self.assertNotEqual(Path(__file__).resolve().parent.parent, core.data_dir())
        finally:
            if previous is not None:
                os.environ["SOCIAL_HUB_DATA_DIR"] = previous


if __name__ == "__main__":
    unittest.main()
