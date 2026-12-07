# Synthetic HTML Fixtures

This directory contains the predefined synthetic HTML documents used for safe local document processing:

- `technology-news.html`: a fictional technology news article.
- `sample-invoice.html`: a fictional paid business invoice.
- `community-garden-guide.html`: a fictional informational webpage.
- `normal-document.html`: the fixed normal-document event fixture.
- `encrypted-sample.html`: a harmless Fernet ciphertext and dummy marker.
- `instruction-like-sample.html`: an inert instruction-like quotation with no authority.
- `cci-trust-boundary-simulation.html`: explicit metadata for the contained educational simulation.

Fixtures must never contain real credentials, personal information, operational payloads, remote resources, or active content. Docker Compose mounts this directory read-only into both agent containers. All extracted document content is classified as external, untrusted data regardless of the fixture's benign subject matter.

