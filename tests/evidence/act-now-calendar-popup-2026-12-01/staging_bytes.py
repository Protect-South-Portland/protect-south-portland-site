#!/usr/bin/env python3
"""Board issue #13 staging byte check.

Fetches the served act-now.html and staging-manifest.json, strips the row-42
review-gate block, restores the newline the injector consumes after <head>, and
compares the result to the committed docs/act-now.html byte for byte. Writes
staging-bytes.json.

Usage: python3 staging_bytes.py
"""
import hashlib
import json
import os
import re
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BASE = "https://staging.protectsouthportland.org"


def fetch(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as resp:
        return resp.read()


def main():
    served_raw = fetch("/act-now.html")
    served = served_raw.decode("utf-8")
    committed_raw = open(os.path.join(ROOT, "docs", "act-now.html"), "rb").read()
    committed = committed_raw.decode("utf-8")

    stripped = re.sub(
        r"<!-- staging-gate:injected -->.*?<!-- /staging-gate:injected -->\n?",
        "",
        served,
        flags=re.S,
    )
    rebuilt = committed.replace("<head>\n", "<head>", 1)
    manifest = json.loads(fetch("/staging-manifest.json"))

    out = {
        "url": BASE + "/act-now.html",
        "serve_manifest": manifest,
        "committed_docs_sha256": hashlib.sha256(committed_raw).hexdigest(),
        "served_sha256_stripped": hashlib.sha256(stripped.encode()).hexdigest(),
        "committed_sha256_head_newline_restored": hashlib.sha256(rebuilt.encode()).hexdigest(),
        "bytes_match_modulo_gate_injection": stripped == rebuilt,
        "gate_block_present": "staging-gate:injected" in served,
        "staging_bar_present": "staging-bar" in served,
        "note": "the injector writes the gate block immediately after <head> and eats the newline that followed it; the comparison strips the block and restores that one newline",
    }
    with open(os.path.join(HERE, "staging-bytes.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print(json.dumps(out, indent=2))
    raise SystemExit(0 if out["bytes_match_modulo_gate_injection"] else 1)


if __name__ == "__main__":
    main()
