"""Headless-browser test of the HTML report: sort headers, filters, view switch.

Fresh temp browser context only (never a real profile, never headful). Needs
out/index.html (run `neo-ranker build`) and Playwright; skips otherwise.
"""
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
PAGE = Path(__file__).resolve().parents[1] / "out" / "index.html"
pytestmark = pytest.mark.skipif(not PAGE.exists(), reason="run neo-ranker build first")


@pytest.fixture(scope="module")
def page():
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        pg.goto(PAGE.as_uri())
        yield pg
        b.close()


def col(pg, label):
    """Text of one column across visible rows (cells carry data-l=<header>)."""
    return pg.eval_on_selector_all(f'#t tbody td[data-l="{label}"]', "els=>els.map(e=>e.textContent.trim())")


def nums(pg, label):
    out = []
    for t in col(pg, label):
        try:
            out.append(float(t.split()[0].replace("*", "")))
        except ValueError:
            out.append(None)
    return out


def reset(pg, view="target"):
    pg.select_option("#view", view)
    for s in ("#cls", "#shape"):
        pg.select_option(s, "")
    pg.fill("#q", "")
    pg.fill("#dv", "")
    pg.uncheck("#notumb")


def header(pg, key):
    pg.click(f'#hd th[data-k="{key}"]')


def test_default_is_rank_ascending(page):
    reset(page)
    r = nums(page, "#")
    assert r[:5] == [1, 2, 3, 4, 5]


def test_dv_header_sorts_asc_then_desc(page):
    reset(page)
    header(page, "dv")
    a = nums(page, "dv km/s")
    assert a == sorted(a) and a[0] < a[-1]
    header(page, "dv")
    d = nums(page, "dv km/s")
    assert d == sorted(d, reverse=True) and d[0] > d[-1]


def test_name_header_sorts_text(page):
    reset(page)
    header(page, "name")
    n = [x for x in col(page, "Name") if x]
    assert n == sorted(n, key=str.casefold) or n == sorted(n)


def test_max_dv_filter_drops_rows_and_respects_bound(page):
    reset(page)
    total = lambda: int(page.inner_text("#count").split(" of ")[1].split()[0])
    before = total()
    page.fill("#dv", "5")
    page.dispatch_event("#dv", "input")
    after = nums(page, "dv km/s")
    assert after and max(after) <= 5
    assert total() < before


def test_class_unknown_filter(page):
    reset(page)
    page.select_option("#cls", "unknown")
    assert all(c in ("n/a", "") for c in col(page, "Class"))
    page.select_option("#cls", "known")
    k = col(page, "Class")
    assert k and all(c not in ("n/a", "") for c in k)


def test_text_filter_matches_designation(page):
    reset(page)
    page.fill("#q", "bennu")
    page.dispatch_event("#q", "input")
    names = col(page, "Name")
    assert names and all("bennu" in n.lower() for n in names)


def test_view_switch_reorders_and_obs_list_has_no_class_or_spin(page):
    reset(page, "target")
    target_order = col(page, "Designation")[:10]
    reset(page, "char")
    assert col(page, "Designation")[:10] != target_order
    reset(page, "obs")
    assert nums(page, "#")[:3] == [1, 2, 3]
    dv = nums(page, "dv km/s")
    assert dv == sorted(dv)
    assert all(c in ("n/a", "") for c in col(page, "Class")[:20])
    assert all(s == "n/a" for s in col(page, "Spin h")[:20])


def test_row_click_opens_detail_panel(page):
    reset(page)
    page.click("#t tbody tr >> nth=0")
    assert page.is_visible("#panel.open")
    assert "Best target" in page.inner_text("#panel")
