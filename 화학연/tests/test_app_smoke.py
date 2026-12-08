"""앱 전체 렌더 스모크 — 예외 없이 그려지고, 검색·연도·탭 위젯이 동작하는지."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture
def at():
    a = AppTest.from_file(APP, default_timeout=60)
    a.run()
    assert not a.exception, a.exception
    return a


def _html(a) -> str:
    return "\n".join(m.value for m in a.markdown)


def test_renders_all_sections(at):
    h = _html(at)
    assert "kh-hero" in h and "kh-kpis" in h and "kh-rel" in h and "kh-grid" in h
    assert [t.label for t in at.tabs] == ["개요", "기사화 내역", "아카이브"]


def test_search_filters_and_reports_counts(at):
    at.text_input(key="q").input("페로브스카이트").run()
    assert not at.exception
    h = _html(at)
    assert "검색 결과" in h and "<mark>페로브스카이트</mark>" in h


def test_search_by_media_name_finds_releases(at):
    at.text_input(key="q").input("뉴시스").run()
    assert not at.exception and "kh-rel" in _html(at)


def test_no_results_shows_empty_state(at):
    at.text_input(key="q").input("존재하지않는검색어zzqx").run()
    assert not at.exception and "kh-empty" in _html(at)


def test_intro_only_first_run_but_slot_stays(at):
    assert 'class="kh-intro"' in _html(at)
    at.run()
    assert 'class="kh-intro"' not in _html(at)


def test_more_button_extends_archive(at):
    before = _html(at).count('class="kh-tile"')
    at.button(key="more_arc").click().run()
    assert _html(at).count('class="kh-tile"') > before


def test_element_tree_before_tabs_is_stable(at):
    """검색 유무로 탭 앞 요소 수가 바뀌면 Streamlit 이 탭을 새 위젯으로 보고 첫 탭으로 튕긴다(실측 버그)."""
    def before_tabs(a):
        kids = list(a.main.children.values())
        return [type(k).__name__ for k in kids[: next(i for i, k in enumerate(kids) if k.type == "tab_container")]]

    at.run()  # 인트로가 빠진 평상 상태
    plain = before_tabs(at)
    at.text_input(key="q").input("AI").run()
    assert before_tabs(at) == plain
