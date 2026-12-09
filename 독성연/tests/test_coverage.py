from datetime import date

from kit_hub import coverage as cv

LEAD = ("□ 국가독성과학연구소(소장 허정두, 이하 ‘KIT’) 환경안전성연구센터 이재혁 책임연구원은 아주대학교 연구진과 "
        "'나노바이오센서' 플랫폼을 개발했다.")


def test_researchers_allow_josa_and_skip_director():
    names = cv.extract_researchers(LEAD)
    assert names[0] == "이재혁"
    assert "허정두" not in names  # 소장 — 모든 기사에 나와 변별력 없음


def test_terms_drop_self_names():
    t = cv.extract_terms(LEAD)
    assert "나노바이오센서" in t and "KIT" not in t


def test_inst_regex_both_names_but_not_lab_or_bare_kit():
    assert cv.INST_RE.search("안전성평가연구소 연구팀") and cv.INST_RE.search("국가독성과학연구소는")
    assert cv.INST_RE.search("독성연과 어깨동무")
    assert not cv.INST_RE.search("흡입독성연구단 박사")      # 부서명 속 '독성연' 오탐 방지
    assert not cv.INST_RE.search("KIT 금오공대 학생")         # 약칭 KIT 는 근거로 쓰지 않는다


def test_query_uses_name_written_in_release():
    old = cv.enrich(cv.Release("1", "미세플라스틱 폐 손상", date(2023, 1, 25), "□ 안전성평가연구소(KIT) 김범석 박사"))
    new = cv.enrich(cv.Release("2", "나노바이오센서 개발", date(2026, 11, 11), LEAD))
    assert all("국가독성과학연구소" not in q for q in cv.build_queries(old))
    assert cv.build_queries(new)[0].startswith("국가독성과학연구소")
    qs = cv.build_queries(new)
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
    r = cv.enrich(cv.Release("1", "혈청 속 항체도 놓치지 않는다…KIT, 나노바이오센서 개발", date(2026, 11, 11), LEAD))
    good = cv.Article("a", "국가독성과학연구소, 혈청 속 항체 잡는 나노바이오센서 개발", "이재혁 책임연구원 연구팀",
                      date(2026, 11, 12), "l", "o")
    other = cv.Article("b", "프로야구 개막", "야구 시즌 시작", date(2026, 11, 12), "l", "o")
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

    assert cc._plain("<b>독성연</b>, AI &quot;신약&quot;") == '독성연, AI "신약"'
