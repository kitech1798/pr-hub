from datetime import date

from krict_hub import coverage as cv

LEAD = ("한국화학연구원 (원장 신석민, 이하 화학연) 나경석 화학AI연구팀장과 한국과학기술원 (KAIST, 총장 배충식) "
        "산업및시스템공학과 박찬영 교수 공동 연구팀은 '원자구조 식별' 기술을 개발했다.")


def test_researchers_allow_josa_and_skip_director():
    names = cv.extract_researchers(LEAD)
    assert names[:2] == ["나경석", "박찬영"]
    assert "신석민" not in names  # 원장 — 모든 기사에 나와 변별력 없음


def test_terms_keep_terms_drop_quotes_and_self():
    t = cv.extract_terms("'원자구조 식별'과 (PCSP) 기술. 그는 \"앞으로 기대된다고 말했다\" (KRICT)")
    assert "원자구조 식별" in t and "PCSP" in t
    assert all("기대" not in x for x in t)
    assert "KRICT" not in t


def test_orgs_drop_self_and_generic():
    o = extract = cv.extract_orgs("한국화학연구원과 서울대학교, 콜마 기술연구원이 참여")
    assert "서울대학교" in o
    assert "한국화학연구원" not in o and "기술연구원" not in extract


def test_queries_anchor_institution_and_are_unique():
    r = cv.enrich(cv.Release("1", "화학 자율실험의 난제 '원자구조 식별', AI로 푼다", date(2026, 11, 30), LEAD))
    qs = cv.build_queries(r)
    assert len(qs) == len(set(qs)) <= cv.MAX_QUERIES
    assert any(q.startswith(cv.INST_FULL) for q in qs)
    assert "나경석 화학연" in qs


def test_date_window_bounds():
    assert cv.date_weight(-4) == 0 and cv.date_weight(61) == 0
    assert cv.date_weight(-3) == 1.0 and cv.date_weight(60) == 0.7


def test_unanchored_article_never_confirmed():
    # 내용이 완전히 같아도 기관명·연구자명이 없으면 '확정' 금지(타 기관 유사 연구 오매칭 방지)
    assert cv.decide(0.99, inst=0, person=0) == "검토"
    assert cv.decide(0.60, inst=1, person=0) == "확정"
    assert cv.decide(0.20, inst=1, person=1) == "제외"


def test_score_release_end_to_end():
    r = cv.enrich(cv.Release("1", "폐플라스틱 열분해유 속 방해꾼, AI와 실험으로 밝혀냈다", date(2026, 11, 9),
                             "한국화학연구원 김도경 박사 연구팀은 폐플라스틱 열분해유의 불순물을 AI로 규명했다."))
    good = cv.Article("a", "화학연, 폐플라스틱 열분해유 방해꾼 AI로 찾았다", "김도경 박사팀 열분해유 불순물 규명",
                      date(2026, 11, 10), "l", "o")
    other = cv.Article("b", "프로야구 개막", "야구 시즌 시작", date(2026, 11, 10), "l", "o")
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
    assert cc.article_key("https://x.com/a/") == cc.article_key("https://www.x.com/a")


def test_plain_title_strips_bold_without_gap():
    import collect_coverage as cc  # noqa: PLC0415

    assert cc._plain("<b>화학연</b>, AI &quot;신소재&quot;") == '화학연, AI "신소재"'
