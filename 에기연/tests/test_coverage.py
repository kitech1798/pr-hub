from datetime import date

from kier_hub import coverage as cv

# 실제 에기연 보도자료 첫 문단 형식(2026-11-30 게시분 구조를 본뜸, 이름은 시험용)
LEAD = ("■ 한국에너지기술연구원(원장 이창근, 이하 '에너지연') 청정연료연구실 천동현 책임연구원 연구진이 "
        "'철계 촉매'의 작동 원리를 밝혀냈다.")


def test_researchers_allow_josa_and_skip_director():
    names = cv.extract_researchers(LEAD)
    assert names[0] == "천동현"
    assert "이창근" not in names  # 원장 — 모든 기사에 나와 변별력 없음


def test_terms_drop_self_names():
    t = cv.extract_terms(LEAD)
    assert "철계 촉매" in t and "에너지연" not in t


def test_inst_regex_names_but_not_other_institutes_or_bare_kier():
    assert cv.INST_RE.search("한국에너지기술연구원 연구팀") and cv.INST_RE.search("에너지연은 13일")
    assert cv.INST_RE.search("에기연과 협약") and cv.INST_RE.search("에너지硏, 수소 기술")
    assert not cv.INST_RE.search("에너지경제연구원 박사")      # 다른 출연연
    assert not cv.INST_RE.search("에너지연구소 개소")          # '에너지연구…'는 다른 기관·부서명
    assert not cv.INST_RE.search("KIER 연구팀")               # 영문 약칭은 근거로 쓰지 않는다


def test_queries_use_full_and_short_names():
    new = cv.enrich(cv.Release("2", "석유 대신 이산화탄소로 항공유", date(2026, 11, 30), LEAD))
    qs = cv.build_queries(new)
    assert qs[0].startswith("한국에너지기술연구원") and any(q.startswith("에너지연 ") for q in qs)
    assert any("천동현" in q for q in qs)
    assert len(qs) == len(set(qs)) <= cv.MAX_QUERIES


def test_date_window_bounds():
    # 게시판이 배포보다 늦게 올라와 기사가 게시일보다 앞선다(최대 6일 실측) → -14일까지 본다
    assert cv.date_weight(-15) == 0 and cv.date_weight(61) == 0
    assert cv.date_weight(-14) == 1.0 and cv.date_weight(-6) == 1.0 and cv.date_weight(60) == 0.7


def test_unanchored_article_never_confirmed():
    assert cv.decide(0.99, inst=0, person=0) == "검토"
    assert cv.decide(0.60, inst=1, person=0) == "확정"
    assert cv.decide(0.20, inst=1, person=1) == "제외"


def test_score_release_end_to_end():
    r = cv.enrich(cv.Release("1", "석유 대신 이산화탄소로 하늘을 난다… 국산 촉매기술 주목", date(2026, 11, 30), LEAD))
    good = cv.Article("a", "에너지연, 이산화탄소로 항공유 만드는 철계 촉매 원리 규명", "천동현 책임연구원 연구진",
                      date(2026, 12, 1), "l", "o")
    other = cv.Article("b", "프로야구 개막", "야구 시즌 시작", date(2026, 12, 1), "l", "o")
    late = cv.Article("c", good.title, good.description, date(2027, 3, 1), "l", "o")
    got = {a.key: st for a, _, st in cv.score_release(r, [good, other, late])}
    assert got == {"a": "확정", "b": "제외", "c": "제외"}


def test_conflict_goes_to_best_release_only():
    rows = [("r1", "k", 0.7, "확정"), ("r2", "k", 0.9, "확정"), ("r1", "j", 0.6, "확정")]
    out = {(r, k): st for r, k, _, st in cv.resolve_conflicts(rows)}
    assert out == {("r1", "k"): "제외", ("r2", "k"): "확정", ("r1", "j"): "확정"}


def test_article_key_keeps_query_ids():
    import collect_coverage as cc  # noqa: PLC0415

    a = cc.article_key("https://www.ggnews.co.kr/news/articleView.html?idxno=123&utm_source=naver")
    b = cc.article_key("https://ggnews.co.kr/news/articleView.html?idxno=456")
    assert a != b and a.endswith("idxno=123")


def test_plain_title_strips_bold_without_gap():
    import collect_coverage as cc  # noqa: PLC0415

    assert cc._plain("<b>에너지연</b>, AI &quot;수소&quot;") == '에너지연, AI "수소"'
