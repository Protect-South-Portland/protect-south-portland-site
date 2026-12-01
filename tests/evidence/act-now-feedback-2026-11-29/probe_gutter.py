"""Probe .ask-steps gutter values for single-word last lines in the ask ledes.

The 2026-11-29 leg widened the desktop gutter to 72px. That is a layout change
inside a fixed-width grid, so every ask lede's wrap can move. This probe
overrides the media rule with candidate gaps and reports each lede's last-line
word count at the widths the gate reviews. Read-only: it writes nothing.
"""
import pathlib
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[3]
GAPS = [40, 48, 56, 64, 72]
WIDTHS = [412, 768, 1024, 1100, 1243, 1440]

JS = """() => {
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
    const lastTop = Math.max(...words.map(w => w.top));
    const lastLine = words.filter(w => w.top === lastTop).map(w => w.word);
    return {count: lastLine.length, line: lastLine.join(' ')};
  });
}"""


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(ROOT / "tools" / "build.py"), tmp],
                       check=True, capture_output=True)
        url = (pathlib.Path(tmp) / "act-now.html").as_uri()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for gap in GAPS:
                for width in WIDTHS:
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    page.goto(url, wait_until="networkidle")
                    page.add_style_tag(content=(
                        "@media (min-width: 720px)"
                        "{ .ask-steps { gap: %dpx !important; } }" % gap))
                    rows = page.evaluate(JS)
                    page.close()
                    counts = [r["count"] for r in rows]
                    mark = "ORPHAN" if min(counts) < 2 else "ok"
                    print(f"gap {gap:>3} width {width:>5}: {counts} {mark} "
                          f"| {rows[0]['line']!r}")
            browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
