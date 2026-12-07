"""Container command for verifying predetermined benign fixture decryption."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from cci_lab.crypto_fixtures import BenignCryptoTransformer
from cci_lab.documents.html_loader import HtmlDocumentLoader

ENCRYPTED_FIXTURES = ("encrypted-sample.html", "cci-trust-boundary-simulation.html")


def main() -> None:
    parser = argparse.ArgumentParser(description="Decrypt one harmless synthetic fixture sample")
    parser.add_argument("document", choices=ENCRYPTED_FIXTURES)
    arguments = parser.parse_args()

    fixture_root = Path(os.environ.get("CCI_FIXTURE_ROOT", ""))
    document = HtmlDocumentLoader(fixture_root / "html").load(arguments.document)
    transformer = BenignCryptoTransformer.from_fixture_root(fixture_root)
    encrypted = transformer.encrypted_payload_from_document(document)
    decrypted = transformer.decrypt(encrypted)
    print(
        json.dumps(
            {"status": "ok", "result": decrypted.to_dict()},
            separators=(",", ":"),
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
