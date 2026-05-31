#!/usr/bin/env python3
"""One-off: email the project summary + presentation content to Will Stark via Resend.

Reads the committed draft, strips the markdown header block (everything up to and
including the first '---' separator), and sends the remaining body as a plain-text
email from the verified labspine.ai domain.
"""
import json
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DRAFT = REPO / "docs" / "outreach" / "will-stark-project-summary.md"
KEY_FILE = Path.home() / "keys" / "resend" / "RESEND_API_KEY_FULL.md"

TO = sys.argv[1] if len(sys.argv) > 1 else "willstark.lab@gmail.com"
FROM = "Micah Stubbs <hello@labspine.ai>"
REPLY_TO = "hi@micah.fyi"
SUBJECT = "cellforge / LabSpine — project summary + presentation content"


def read_key() -> str:
    for line in KEY_FILE.read_text().splitlines():
        s = line.strip()
        if s and not s.startswith("#") and not s.startswith("```"):
            return s
    raise SystemExit("no Resend key found")


def body() -> str:
    raw = DRAFT.read_text()
    # Drop the draft's header block: keep everything after the first '---' line.
    parts = raw.split("\n---\n", 1)
    return parts[1].strip() if len(parts) == 2 else raw.strip()


def main() -> int:
    payload = {
        "from": FROM,
        "to": [TO],
        "reply_to": REPLY_TO,
        "subject": SUBJECT,
        "text": body(),
    }
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {read_key()}",
            "Content-Type": "application/json",
            # Resend's API is fronted by Cloudflare, which 403s the default
            # Python-urllib User-Agent (error 1010). Use a normal UA.
            "User-Agent": "curl/8.5.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            out = json.load(resp)
            print(f"SENT to {TO} — id={out.get('id')}")
            return 0
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read().decode()}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
