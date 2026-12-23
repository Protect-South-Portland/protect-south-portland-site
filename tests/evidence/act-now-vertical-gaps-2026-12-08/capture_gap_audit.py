"""Record the vertical-gap audit evidence for the act-now ask-panel leg.

Runs the suite's gap audit (tests/test_vertical_gap_uat.py) over every built
page at 412 and 1440 against a fresh `--today 2026-11-30` build, writes the
findings JSON, and captures a screenshot of the featured ask panel at 1440.

Usage (from the worktree root, bb on PATH):
  <repo .venv>/bin/python tests/evidence/act-now-vertical-gaps-2026-12-08/capture_gap_audit.py red
  <repo .venv>/bin/python tests/evidence/act-now-vertical-gaps-2026-12-08/capture_gap_audit.py green

The state name labels the outputs: gap-audit-<state>.json and
ask-panel-<state>-1440.png. The 2026-12-08 red run measured the unfixed
c9426dc tree: act-now.html@1440 carried a 240px hole between the right
column's two ask paragraphs plus a 196px hole between the report paragraph
and its bottom-pinned button (the button hole is the row-152 shared-axis
signature the audit deliberately exempts; both numbers are recorded here).
"""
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


def main(state: str) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, tvgu.BUILD, "--today", "2026-11-30", tmp],
                       check=True, capture_output=True)
        docs = pathlib.Path(tmp)
        session = us.bb_open()
        try:
            results = tvgu.run_gap_audit(session, docs)
            base = docs.as_uri().rstrip("/") + "/"
            shot_js = f"""const p = await browser.getPage('main');
await p.setViewport({{width: 1440, height: 900}});
await p.goto('{base}act-now.html', {{waitUntil: 'load'}});
await new Promise(r => setTimeout(r, 400));
const panel = await p.$('.callout--ask');
await panel.screenshot({{path: '{HERE / f"ask-panel-{state}-1440.png"}'}});
return 'ok';"""
            us.run_script(session, shot_js, timeout_ms=90000)
        finally:
            us.bb_close(session)

    out = HERE / f"gap-audit-{state}.json"
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    flagged = [(page, width, f) for page, widths in results.items()
               for width, findings in widths.items()
               if isinstance(findings, list)
               for f in findings]
    print(f"wrote {out.relative_to(ROOT)}: {len(flagged)} findings")
    for page, width, f in flagged:
        print(f"  {page}@{width}: {f['container']} x={f['column_left_px']} "
              f"gap={f['gap_px']}px bands {f['above_band']}->{f['below_band']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "red"))
