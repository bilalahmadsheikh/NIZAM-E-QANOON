"""Run the Nizam API with the document factory and NO database (D-319): for demos, for the app's Documents tab, and for
working on the factory on a machine that does not hold the 14.6 GB corpus.

    python tools/documents_dev_server.py                       # http://127.0.0.1:8080, approved templates only
    python tools/documents_dev_server.py --drafts              # also serve drafts (testing)
    python tools/documents_dev_server.py --admin-token TOKEN   # turn template management on
    python tools/documents_dev_server.py --lan                 # listen on the network, so a phone can reach it

It is the real application (nizam.api.library.create_app) with an empty library repository, so /v1/documents/* works
completely and /v1/law/* answers 503 "temporarily unavailable". With the database up, start the API the normal way
(`./nz api`): the document routes are part of it and need nothing extra.

The token can also come from NIZAM_DOCUMENTS_ADMIN_TOKEN. It is never printed.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class EmptyLibrary:
    """Stands in for nizam.storage.library_read.LibraryRead: opens nothing, so every law route says 503."""

    def open(self) -> None:
        pass

    def close(self) -> None:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--lan", action="store_true", help="listen on all interfaces (default: this computer only)")
    parser.add_argument("--drafts", action="store_true", help="serve templates that are still drafts")
    parser.add_argument("--admin-token", default=None, help="turn on template management with this token")
    parser.add_argument("--data-dir", default=None, help="the template folder (default: data/documents)")
    args = parser.parse_args()

    if args.drafts:
        os.environ["NIZAM_DOCUMENTS_ALLOW_DRAFTS"] = "true"
    if args.admin_token:
        os.environ["NIZAM_DOCUMENTS_ADMIN_TOKEN"] = args.admin_token
    if args.data_dir:
        os.environ["NIZAM_DOCUMENTS_DIR"] = args.data_dir

    import uvicorn

    from nizam.api.library import create_app

    app = create_app(EmptyLibrary())
    service = app.state.documents
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    print(f"documents: {len(service.served())} served from {service.settings.data_dir}; "
          f"drafts {'on' if service.settings.allow_drafts else 'off'}; "
          f"management {'on' if service.settings.management_enabled else 'off'}; "
          f"PDF {'available' if service.pdf_available else 'needs LibreOffice'}", flush=True)
    uvicorn.run(app, host=host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
