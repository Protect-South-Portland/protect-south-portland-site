"""Before/after crops for the operator's wrapped-pill centering report (2026-11-29).

The report named the "GET DIRECTIONS TO 637 HIGHLAND AVE" pill. That label
lives on dec-1-workshop.html, not act-now.html: the act-now ask-step rows hold
"Email the Council" and "Add to Calendar" / "More details", all single-line at
phone width, so they never showed the defect. The .btn rule this leg changes is
global, so the workshop page's directions pill is the real witness.

before: production (still the pre-change build)
after:  the local rebuild in this worktree (file://)
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "tests" / "evidence" / "act-now-feedback-2026-11-29"
AFTER = (ROOT / "docs" / "dec-1-workshop.html").as_uri()
BEFORE = "https://www.protectsouthportland.org/dec-1-workshop.html"
WIDTHS = [412, 768]
# the CTA row, then the directions pill itself (first .btn--cta in the row)
TARGETS = {
    "ctarow": ".cta-row",
    "directions": ".cta-row a.btn--cta",
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for label, url in (("before", BEFORE), ("after", AFTER)):
            for width in WIDTHS:
                page = browser.new_page(viewport={"width": width, "height": 900})
                page.goto(url, wait_until="networkidle")
                for name, selector in TARGETS.items():
                    loc = page.locator(selector).first
                    if loc.count() == 0:
                        print(f"{label} {width} {name}: selector absent", file=sys.stderr)
                        continue
                    path = OUT / f"{label}-{name}-{width}.png"
                    loc.screenshot(path=str(path))
                    print(f"{label} {width} {name} -> {path.relative_to(ROOT)}")
                page.close()
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
