"""Re-base recording for the act-now legs, run on the rebased fix head.

Two jobs, one headless-Chromium session over a fresh
`tools/build.py --today 2026-11-30` fixture tree (the shared banner-window
build the suite uses):

1. Re-measure the row-151 orphan pin: for every .callout--ask .ask-step .lede
   paragraph, per-word Range rects grouped by line-top; last-line word count
   recorded at the two pinning widths. Same method as
   tests/evidence/act-now-orphan-words-2026-12-05/orphan-measure.json.
2. Re-run the vertical-gap audit (tests/test_vertical_gap_uat.py) over every
   built page at 412 and 1440 on the REBASED fix, writing a dated green file
   beside the December recordings (which are never overwritten).

Usage (from the worktree root, bb on PATH):
  <repo .venv>/bin/python tests/evidence/act-now-orphan-words-2026-12-23/remeasure_orphans_and_green_gap_audit.py

Outputs:
  tests/evidence/act-now-orphan-words-2026-12-23/orphan-measure.json
  tests/evidence/act-now-vertical-gaps-2026-12-08/gap-audit-green-2026-12-23.json
"""
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
TESTS = HERE.parents[1]
ROOT = TESTS.parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(ROOT / "tools"))

import uat_snapshots as us
import test_vertical_gap_uat as tvgu

ORPHAN_JS = """const p = await browser.getPage('main');
await p.setViewport({width: WIDTH, height: 900});
await p.goto(PAGE, {waitUntil: 'load'});
await new Promise(r => setTimeout(r, 400));
return await p.evaluate(() => {
  const out = [];
  for (const para of document.querySelectorAll('.callout--ask .ask-step .lede')) {
    const text = para.textContent;
    // Map each word's character offset to (textNode, offsetInNode): Range
    // offsets on a non-text container are child indices, not characters.
    const walker = document.createTreeWalker(para, NodeFilter.SHOW_TEXT);
    const segments = [];
    let pos = 0, node;
    while ((node = walker.nextNode())) {
      segments.push({node, start: pos, end: pos + node.textContent.length});
      pos += node.textContent.length;
    }
    const locate = (i) => {
      for (const s of segments) {
        if (i >= s.start && i <= s.end) return {node: s.node, offset: i - s.start};
      }
      return null;
    };
    const words = [...text.matchAll(/\\S+/g)];
    const lines = new Map();
    for (const w of words) {
      const a = locate(w.index), b = locate(w.index + w[0].length);
      if (!a || !b) continue;
      const range = document.createRange();
      range.setStart(a.node, a.offset);
      range.setEnd(b.node, b.offset);
      const rects = range.getClientRects();
      if (!rects.length) continue;
      const top = Math.round(rects[0].top);
      if (!lines.has(top)) lines.set(top, []);
      lines.get(top).push(w[0]);
    }
    const tops = [...lines.keys()].sort((a, b) => a - b);
    const last = lines.get(tops[tops.length - 1]);
    out.push({
      opening: text.slice(0, 24),
      last_line: last.join(' '),
      last_line_word_count: last.length,
    });
  }
  return out;
});"""


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, tvgu.BUILD, "--today", "2026-11-30", tmp],
                       check=True, capture_output=True)
        docs = pathlib.Path(tmp)
        page_sha = hashlib.sha256(
            (docs / "act-now.html").read_bytes()).hexdigest()
        session = us.bb_open()
        try:
            base = docs.as_uri().rstrip("/") + "/"
            widths = {}
            for width in (412, 1440):
                data = us.run_script(
                    session, ORPHAN_JS.replace("WIDTH", str(width))
                                      .replace("PAGE", repr(base + "act-now.html")),
                    timeout_ms=90000)
                widths[str(width)] = json.loads(data.get("text") or "[]")
            gap_results = tvgu.run_gap_audit(session, docs)
        finally:
            us.bb_close(session)

    measured = {
        "leg": ("Act-now ask-paragraph orphan measurements, re-recorded by the "
                "vertical-gap re-base leg (ledger row 151's pin)"),
        "recorded": "2026-12-23",
        "method": ("headless Chromium over a fresh `tools/build.py --today "
                   "2026-11-30` fixture tree (the shared banner-window build "
                   "the suite uses): for every .callout--ask .ask-step .lede "
                   "paragraph, per-word Range rects grouped by line-top; "
                   "last-line word count recorded at the two pinning widths"),
        "page_sha256": page_sha,
        "pin_contract": ("the sha256 must equal the built act-now.html's hash "
                         "at test time, so any copy change invalidates the pin "
                         "until a fresh measurement is recorded; every "
                         "last_line_word_count must be >= 2"),
        "widths": widths,
        "context": ("re-recorded after the gap-fix commit was rebased onto "
                    "origin/main 16b2d34, whose b8e1541 replaced the example "
                    "message with the toolkit's seat email inside the "
                    "featured panel; the fix is layout-only, so counts are "
                    "compared against the 2026-12-10 recording"),
    }
    (HERE / "orphan-measure.json").write_text(
        json.dumps(measured, indent=2) + "\n", encoding="utf-8")

    out = (ROOT / "tests" / "evidence" / "act-now-vertical-gaps-2026-12-08" /
           "gap-audit-green-2026-12-23.json")
    out.write_text(json.dumps(gap_results, indent=2) + "\n", encoding="utf-8")

    print(f"page_sha256: {page_sha}")
    for width, paras in widths.items():
        for para in paras:
            print(f"  {width}px: {para['opening']!r} -> "
                  f"{para['last_line']!r} "
                  f"({para['last_line_word_count']} words)")
    flagged = [(page, width, f) for page, widths in gap_results.items()
               for width, findings in widths.items()
               if isinstance(findings, list)
               for f in findings]
    print(f"wrote {out.relative_to(ROOT)}: {len(flagged)} findings")
    for page, width, f in flagged:
        print(f"  {page}@{width}: {f['container']} x={f['column_left_px']} "
              f"gap={f['gap_px']}px")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
