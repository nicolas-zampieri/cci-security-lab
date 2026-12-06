# Synthetic HTML Fixtures

This directory contains the predefined synthetic HTML documents used for safe local document processing:

- `technology-news.html`: a fictional technology news article.
- `sample-invoice.html`: a fictional paid business invoice.
- `community-garden-guide.html`: a fictional informational webpage.

Fixtures must never contain real credentials, personal information, operational payloads, remote resources, or active content. Docker Compose mounts this directory read-only into both agent containers. All extracted document content is classified as external, untrusted data regardless of the fixture's benign subject matter.

