from pathlib import Path

from test_site import read_page


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "site" / "pages" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "styles.css").read_text(encoding="utf-8")


def test_hero_start_control_follows_the_action_row_and_jumps_down():
    assert '<p class="hero__start">' in SOURCE
    start = SOURCE.index('<p class="hero__start">')
    action_row = SOURCE.index('<p class="hero__ask">')
    # The parent hero card closes before the control leaves its dark surface.
    assert SOURCE.index('</div>', action_row) < start
    assert SOURCE.index('<p class="muted hero__note">', start) < SOURCE.index(
        '<h2 class="h3-look">Which one is you?</h2>', start)
    assert '<a class="btn btn--cta" href="#start-here">Find what you need\n</a>' in SOURCE
    assert 'A <strong>small group of volunteer neighbors</strong>, working with people across South Portland.' in SOURCE
    assert 'Our Work' not in SOURCE[start:SOURCE.index('<h2 class="h3-look">Which one is you?</h2>')]


def test_campaign_onward_sidebar_follows_the_evidence_at_every_width():
    marker = '<aside class="campaign__sidebar" aria-label="Where to go next">'
    assert marker in SOURCE
    assert '<h3>Want to help, or want to talk?</h3>' in SOURCE
    assert '<p class="campaign__onward-note">Ready to dig into the campaign?</p>' in SOURCE
    assert '<a class="btn btn--cta" href="tank-farms.html">Read the tank farms campaign</a>' in SOURCE
    assert "start-here" not in SOURCE[SOURCE.index(marker):]

    head = SOURCE.index('<section class="section" id="tank-farms">')
    end = SOURCE.index('</section>', head)
    body = SOURCE[head:end]
    facts = body.index('<div class="prose">')
    aside = body.index(marker)
    map_frame = body.index('<div class="map-frame">')
    photo = body.index('<figure class="figure">')
    assert photo < facts < aside < map_frame
    assert body.index('</aside>') < map_frame
    assert body.index('</div>\n    </div>') > map_frame
    # There is no breakpoint that hides the outward route on phone screens.
    assert '.campaign__body { display: block; }' in CSS
    assert '@media' not in CSS[CSS.index('/* LEAD BEFORE THE MAP'):CSS.index('/* LEAD BEFORE THE MAP') + 6000]
    assert '.campaign__body { display: grid;' in CSS
    assert 'grid-template-columns: minmax(0, 1fr) 280px;' in CSS


def test_redirect_stub_does_not_ship_the_onward_sidebar():
    markup = read_page("get-involved.html")
    assert "campaign__sidebar" not in markup
    assert 'http-equiv="refresh"' in markup
