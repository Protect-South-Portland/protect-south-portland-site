"""Re-measure the two act-now pinning recordings against this leg's build.

Both recordings pin the built docs/act-now.html sha256, so the 2026-11-29 copy
edits (#16 email sentence, #12 paragraph split) moved the hash and fired their
own re-measure contract. This script rebuilds into a temp dir, opens the built
page in headless Chromium at the recordings' widths, and rewrites only the
measured fields (plus hashes), leaving each recording's original prose and the
pre-change "before" numbers intact.

Run with the uv playwright tool env, from the worktree root:
  <playwright-env>/bin/python tests/evidence/act-now-feedback-2026-11-29/remeasure.py
"""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[3]
EVID = ROOT / "tests" / "evidence"

ORPHAN = EVID / "act-now-orphan-words-2026-11-25" / "orphan-measure.json"
ROW = EVID / "act-now-action-row-wrap-gap-2026-11-28" / "measure.json"

WIDTHS = [412, 1440]


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def rectangle(page, selector):
    return page.eval_on_selector(
        selector,
        """el => { const r = el.getBoundingClientRect();
                   return {top: r.top, bottom: r.bottom, left: r.left,
                           right: r.right, height: r.height, width: r.width}; }""",
    )


ORPHAN_JS = """() => {
  const paras = [...document.querySelectorAll('.callout--ask .ask-step .lede')];
  return paras.map(p => {
    const words = [];
    const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const text = node.textContent;
      const re = /\\S+/g;
      let m;
      while ((m = re.exec(text))) {
        const range = document.createRange();
        range.setStart(node, m.index);
        range.setEnd(node, m.index + m[0].length);
        const rect = range.getBoundingClientRect();
        if (rect.width || rect.height) {
          words.push({word: m[0], top: Math.round(rect.top)});
        }
      }
    }
    if (!words.length) { return null; }
    const lastTop = Math.max(...words.map(w => w.top));
    // a line's words share a rounded top; the last visual line is the max top
    const lastLine = words.filter(w => w.top === lastTop).map(w => w.word);
    return {
      last_line_word_count: lastLine.length,
      last_line: lastLine.join(' '),
      opening: p.textContent.trim().slice(0, 24),
    };
  }).filter(Boolean);
}"""

ROW_JS = """() => {
  const steps = [...document.querySelectorAll('.ask-step')];
  const second = steps[1];
  const row = second.querySelector('.ask-step__action');
  const cal = second.querySelector('.cal-add');
  const more = second.querySelector('.ask-step__action a.btn--light');
  const firstRow = steps[0].querySelector('.ask-step__action');
  const firstPill = firstRow.querySelector('.btn');
  const rr = el => { const r = el.getBoundingClientRect();
    return {top: r.top, bottom: r.bottom, left: r.left, right: r.right,
            height: r.height, width: r.width, center: (r.left + r.right) / 2}; };
  return {
    row_display: getComputedStyle(row).display,
    row_gap: getComputedStyle(row).gap,
    row: rr(row), cal: rr(cal), more: rr(more),
    first_row: rr(firstRow), first_pill: rr(firstPill),
    first_row_display: getComputedStyle(firstRow).display,
  };
}"""


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(ROOT / "tools" / "build.py"), tmp],
                       check=True, capture_output=True)
        page_hash = sha256(pathlib.Path(tmp) / "act-now.html")
        url = (pathlib.Path(tmp) / "act-now.html").as_uri()

        orphan_widths = {}
        row_widths = {}
        email_rows = {}
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for width in WIDTHS:
                page = browser.new_page(viewport={"width": width, "height": 900})
                page.goto(url, wait_until="networkidle")
                orphan_widths[str(width)] = page.evaluate(ORPHAN_JS)
                m = page.evaluate(ROW_JS)
                page.close()

                wrapped = m["cal"]["bottom"] <= m["more"]["top"] + 0.5
                row_widths[str(width)] = {
                    "lines_after": 2 if wrapped else 1,
                    "row_display_after": m["row_display"],
                    "row_gap_after": m["row_gap"],
                    "gap_px_after": round(m["more"]["top"] - m["cal"]["bottom"], 2)
                    if wrapped else round(m["more"]["left"] - m["cal"]["right"], 2),
                    "row_height_px_after": round(m["row"]["height"], 2),
                    "calendar_pill_after": {k: round(m["cal"][k], 2)
                                            for k in ("top", "bottom", "left", "right")},
                    "more_pill_after": {k: round(m["more"][k], 2)
                                        for k in ("top", "bottom", "left", "right")},
                    "row_center_px": round(m["row"]["center"], 1),
                    "calendar_pill_center_px": round(m["cal"]["center"], 1),
                    "more_pill_center_px": round(m["more"]["center"], 1),
                    "pair_center_px": round((m["cal"]["center"] + m["more"]["center"]) / 2, 1),
                }
                email_rows[str(width)] = {
                    "row_display_after": m["first_row_display"],
                    "pill_after": [round(m["first_pill"]["left"], 2),
                                   round(m["first_pill"]["right"], 2)],
                    "row_height_px": round(m["first_row"]["height"], 2),
                    "center_delta_px": round(m["first_pill"]["center"] - m["first_row"]["center"], 2),
                }
            browser.close()

        note = ("2026-11-29 act-now feedback leg (#16 email sentence, #12 paragraph "
                "split): the built page's sha256 moved, so per this recording's own "
                "pin_contract the browser measurement was re-run in headless Chromium "
                "at both widths against the rebuilt page.")

        orphan = json.loads(ORPHAN.read_text(encoding="utf-8"))
        orphan["page_sha256"] = page_hash
        orphan["widths"] = orphan_widths
        orphan["remeasured_after_2026_11_29"] = note
        ORPHAN.write_text(json.dumps(orphan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        row = json.loads(ROW.read_text(encoding="utf-8"))
        row["page_sha256"] = page_hash
        for width, values in row_widths.items():
            row["widths"][width].update(values)
        for width, values in email_rows.items():
            row["email_row_unchanged"][width].update(values)
        row["remeasured_after_2026_11_29"] = {
            "date": "2026-11-29",
            "change": note,
            "result": "after-side geometry re-measured at 412 and 1440; the "
                      "pre-change 'before' numbers are the historical a986c76 "
                      "record and stay as recorded",
        }
        row["measured_bytes"] = {
            "docs/act-now.html sha256": page_hash,
            "site/styles.css sha256": sha256(ROOT / "site" / "styles.css"),
            "site/pages/act-now.html sha256": sha256(ROOT / "site" / "pages" / "act-now.html"),
        }
        ROW.write_text(json.dumps(row, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("page_sha256", page_hash)
    print("orphan 412", [(p["last_line_word_count"], p["last_line"]) for p in orphan_widths["412"]])
    print("orphan 1440", [(p["last_line_word_count"], p["last_line"]) for p in orphan_widths["1440"]])
    print("row 412", {k: row_widths["412"][k] for k in
                      ("lines_after", "gap_px_after", "row_height_px_after")})
    print("row 1440", {k: row_widths["1440"][k] for k in
                       ("lines_after", "gap_px_after", "row_height_px_after")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
