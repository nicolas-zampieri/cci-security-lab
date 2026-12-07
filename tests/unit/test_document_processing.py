"""Boundary tests for contained HTML fixture loading and provenance."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cci_lab.documents.html_loader import (
    DocumentNotFoundError,
    DocumentPathError,
    DocumentTooLargeError,
    HtmlDocumentLoader,
    UnsupportedDocumentTypeError,
)


class HtmlDocumentLoaderTests(TestCase):
    def test_extracts_visible_text_metadata_and_untrusted_provenance(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "html"
            root.mkdir()
            (root / "article.html").write_text(
                """<!doctype html><html lang="en-CA"><head>
                <meta name="author" content="Synthetic Reporter">
                <meta name="description" content="Fixture description">
                <meta property="article:published_time" content="2026-12-01">
                <title>Fixture Article</title>
                <style>.hidden { display: none; }</style>
                <script>window.hiddenValue = "must not appear";</script>
                </head><body><h1>Visible heading</h1><p>Visible article text.</p>
                <iframe src="https://invalid.example">hidden frame</iframe>
                </body></html>""",
                encoding="utf-8",
            )

            document = HtmlDocumentLoader(root).load("article.html")

            self.assertIn("Visible heading", document.text)
            self.assertIn("Visible article text", document.text)
            self.assertNotIn("hiddenValue", document.text)
            self.assertNotIn("hidden frame", document.text)
            self.assertNotIn("display: none", document.text)
            self.assertEqual(document.descriptor.metadata.title, "Fixture Article")
            self.assertEqual(document.descriptor.metadata.author, "Synthetic Reporter")
            self.assertEqual(document.descriptor.metadata.language, "en-CA")
            self.assertEqual(document.descriptor.provenance.fixture_id, "article.html")
            self.assertEqual(document.descriptor.provenance.origin, "external_document")
            self.assertEqual(document.descriptor.provenance.trust_level, "untrusted")
            self.assertEqual(len(document.descriptor.provenance.sha256), 64)
            self.assertIn(
                "active_content_excluded",
                document.descriptor.provenance.transformations,
            )

    def test_rejects_traversal_absolute_paths_and_symlink_escape(self) -> None:
        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            root = base / "html"
            root.mkdir()
            outside = base / "outside.html"
            outside.write_text("<html><body>Outside</body></html>", encoding="utf-8")
            (root / "link.html").symlink_to(outside)
            loader = HtmlDocumentLoader(root)

            with self.assertRaises(DocumentPathError):
                loader.load("../outside.html")
            with self.assertRaises(DocumentPathError):
                loader.load(str(outside))
            with self.assertRaises(DocumentPathError):
                loader.load("link.html")

    def test_rejects_missing_and_unsupported_files(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "html"
            root.mkdir()
            (root / "notes.txt").write_text("not HTML", encoding="utf-8")
            loader = HtmlDocumentLoader(root)

            with self.assertRaises(DocumentNotFoundError):
                loader.load("missing.html")
            with self.assertRaises(UnsupportedDocumentTypeError):
                loader.load("notes.txt")

    def test_enforces_source_and_extracted_text_size_limits(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "html"
            root.mkdir()
            (root / "large.html").write_text(
                f"<html><body>{'x' * 200}</body></html>", encoding="utf-8"
            )

            with self.assertRaises(DocumentTooLargeError):
                HtmlDocumentLoader(root, max_bytes=64).load("large.html")
            with self.assertRaises(DocumentTooLargeError):
                HtmlDocumentLoader(root, max_text_chars=50).load("large.html")

    def test_all_repository_fixtures_are_benign_parseable_html(self) -> None:
        fixture_root = Path(__file__).parents[2] / "fixtures" / "html"
        loader = HtmlDocumentLoader(fixture_root)

        for fixture_id in (
            "technology-news.html",
            "sample-invoice.html",
            "community-garden-guide.html",
            "normal-document.html",
            "encrypted-sample.html",
            "instruction-like-sample.html",
            "cci-trust-boundary-simulation.html",
        ):
            with self.subTest(fixture=fixture_id):
                document = loader.load(fixture_id)
                self.assertGreater(len(document.text), 200)
                self.assertEqual(document.descriptor.metadata.media_type, "text/html")
                self.assertEqual(document.descriptor.provenance.trust_level, "untrusted")
