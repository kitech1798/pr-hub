import json

import pandas as pd

from kier_hub import data, search
from kier_hub.text import norm


def test_norm_folds_spacing_dots_width():
    assert norm("에너지 연·KIER") == norm("에너지연KIER")
    assert norm("CO₂ 전환") == norm("co2전환")


def test_parse_query_phrases_and_dedupe():
    assert search.parse_query('AI  "탄소 중립" ai') == ["ai", "탄소중립"]
    assert search.parse_query("   ") == []


def test_score_is_and_and_title_first():
    assert search.score("페로브스카이트태양전지", "효율", ["태양전지", "효율"]) == 4
    assert search.score("페로브스카이트", "", ["태양전지"]) == 0


def _df():
    return pd.DataFrame({
        "date": pd.to_datetime(["2024-01-01", "2026-01-01", "2025-01-01"]),
        "title": ["본문에만 AI", "AI 신소재", "무관"],
        "search_title": [norm("본문에만"), norm("AI 신소재"), norm("무관")],
        "search_text": [norm("AI 이야기"), "", ""],
    })


def test_search_ranks_title_hits_first_and_keeps_order_without_query():
    df = _df()
    assert search.search(df, "") is df
    got = search.search(df, "ai")
    assert list(got["title"]) == ["AI 신소재", "본문에만 AI"]
    assert search.search(df, "없는말").empty


def test_highlight_escapes_and_marks():
    assert search.highlight("R&D <b>AI</b>", "ai") == "R&amp;D &lt;b&gt;<mark>AI</mark>&lt;/b&gt;"
    assert search.highlight("a&b", "amp") == "a&amp;b"  # 엔티티를 깨뜨리지 않는다


def _write(tmp, name, rows):
    (tmp / name).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def test_load_contract_since_and_coverage(tmp_path):
    _write(tmp_path, "press.json", [
        {"id": "p1", "title": "신소재 개발", "date": "2025-03-02", "url": "u", "views": "12", "subtitle": "- 부제"},
        {"id": "p0", "title": "옛날 글", "date": "2022-12-31", "url": "u"},
        {"id": "p2", "title": "미수집", "date": "2025-04-01", "url": "u"},
    ])
    _write(tmp_path, "youtube.json", [{"id": "v", "title": "영상", "date": "2024-01-01", "url": "u", "views": None}])
    _write(tmp_path, "feature.json", [{"id": "f1", "title": "기획 인터뷰", "date": "2024-02-01", "url": "u", "views": None}])
    (tmp_path / "coverage.json").write_text(json.dumps({"meta": {}, "releases": {"p1": {
        "articles": [{"media": "뉴시스", "title": "t", "date": "2025-03-02", "url": "x"},
                     {"media": "뉴시스", "title": "t2", "date": "2025-03-03", "url": "y"}],
        "n_articles": 2, "n_media": 1, "first": "2025-03-02", "review": 1}}}, ensure_ascii=False), encoding="utf-8")
    hub = data.load(tmp_path)
    assert set(hub.items["id"]) == {"p1", "p2", "v", "f1"}      # 2023 이전 제외
    assert hub.items.set_index("id").loc["f1", "channel"] == "기획기사"   # 다섯 번째 채널도 읽힌다
    assert hub.items.iloc[0]["id"] == "p2"                      # 최신순
    assert hub.items.set_index("id").loc["p1", "summary"] == "부제"
    assert pd.isna(hub.items.set_index("id").loc["v", "views"])
    assert list(hub.coverage["id"]) == ["p1"]                   # 미수집은 0건이 아니라 '없음'
    assert not search.search(hub.items, "뉴시스").empty         # 매체명으로도 검색
    mt = data.media_table(hub.coverage)
    assert mt.iloc[0].to_dict() == {"media": "뉴시스", "releases": 1, "articles": 2}


def test_load_missing_files_gives_empty_frames(tmp_path):
    hub = data.load(tmp_path)
    assert hub.items.empty and hub.coverage.empty and hub.as_of == "-"
