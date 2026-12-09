"""보도자료 ↔ 네이버 뉴스 기사 매칭 (독성연판).

KITECH 성과분석 프로젝트(`교육/보도자료 성과분석/src/prc/match.py`)의 검증된 방식을 이식했다.
그대로 가져온 것: 신호 4종(내용 유사도·기관명·연구자명·고유 용어), 가중치, 날짜 창(KITECH -3~+60일 → 독성연은 -14~+60일, 아래 주석),
임계값(확정 0.55 / 검토 0.35), '기관명·연구자명 둘 다 없으면 확정 금지' 규칙.
바꾼 것: 기관명 패턴(옛 이름·새 이름 둘 다), 불용어.
기관명 변경: 안전성평가연구소 → 국가독성과학연구소(2025). 보도자료 본문에 쓰인 이름으로 검색한다.

⚠ 임계값은 KITECH 평가셋으로 보정된 값이다. 독성연 평가셋은 아직 없으므로
  '확정' 수치는 추정치이며 화면에도 그렇게 밝힌다(§7-3).
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

INST_NEW, INST_OLD, INST_SHORT = "국가독성과학연구소", "안전성평가연구소", "KIT"
# 'KIT'는 금오공대 등도 쓰는 약칭이라 기관 확인 근거로 쓰지 않는다(검색어 보조로만)
INST_RE = re.compile(r"국가독성과학연구소|독성과학연구소|안전성평가연구소|안전성평가연|독성연(?!구)|안전성硏|독성과학硏")  # 독성연구단·독성연구센터 제외

THRESH_CONFIRM, THRESH_REVIEW = 0.55, 0.35
# 독성연 누리집은 배포 '뒤에' 게시판에 올린다(첫 기사가 게시일 -1~-3일에 몰리고 -3에서 잘림, 같은 날 4건 일괄 게시 2회 실측,
# 살충제·태반 보도자료는 기사가 게시일 4~6일 전). → KITECH·화학연의 -3일 대신 -14일.
WINDOW_BEFORE, WINDOW_AFTER = 14, 60
TEXT_SIM_SATURATION = 0.35
W_TEXT, W_INST, W_PERSON, W_TERM = 0.40, 0.20, 0.20, 0.20
MAX_QUERIES = 6

_TITLES = "책임연구원|선임연구원|연구위원|박사과정|박사|교수|본부장|센터장|단장|소장|팀장|실장|원장|대표"
_RESEARCHER_RE = re.compile(
    rf"(?<![가-힣])((?:[가-힣]{{2,4}}\s*[·ㆍ,]\s*)*[가-힣]{{2,4}})\s*(?:[가-힣A-Za-z]{{0,12}}?)({_TITLES})(?![가-힣]{{2}})"  # 조사 1글자(팀장과·교수는)는 허용
)
_NOT_NAMES = {
    "공동", "연구", "연구팀", "연구원", "그룹", "센터", "본부", "기술", "개발", "이번", "해당", "국내",
    "연구소", "독성연", "평가연", "국가", "정부", "기관", "책임", "선임", "교신", "제1", "저자", "대학", "관계자", "전문", "협력", "지원", "신임", "초대",
}
_QUOTED_RE = re.compile(r"[‘'“\"「『]([^‘’'“”\"」』\n]{2,60})[’'”\"」』]")
_ACRONYM_RE = re.compile(r"\(([A-Z][A-Za-z0-9\-]{1,14})(?=[,)\s])")
_ORG_RE = re.compile(r"([가-힣A-Za-z]{2,15}(?:대학교|병원|연구원|공사|공단|재단))")
_SELF = {"국가독성과학연구소", "안전성평가연구소", "독성과학연구소"}
STOPWORDS = {
    "KIT", "국가독성과학연구소", "안전성평가연구소", "연구소", "연구원", "연구", "연구팀", "기술", "개발", "활용", "적용", "성공",
    "이번", "기존", "세계", "최초", "국내", "성능", "효과", "결과", "통해", "위해", "가능", "소재",
    "독성", "분야", "위한", "통한", "대한", "규모", "체결", "계약", "기술이전", "산업", "기업", "지원", "협력", "추진", "개최", "선정", "체결", "업무협약", "MOU",
}


@dataclass
class Release:
    id: str
    title: str
    date: date
    text: str = ""  # 부제 + 본문 앞부분
    researchers: list[str] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)
    orgs: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)


@dataclass
class Article:
    key: str
    title: str
    description: str
    pub: date
    link: str
    originallink: str


# ---------- 신호 추출 ----------
def extract_researchers(text: str) -> list[str]:
    out: list[str] = []
    for m in _RESEARCHER_RE.finditer(text):
        if m.group(2) in ("원장", "소장"):  # 기관장 이름은 모든 기관 기사에 나와 변별력이 없다
            continue
        for raw in re.split(r"\s*[·ㆍ,]\s*", m.group(1)):
            n = raw.strip()
            if 2 <= len(n) <= 3 and n not in _NOT_NAMES and n not in out:
                out.append(n)
    return out[:4]


def extract_terms(text: str) -> list[str]:
    out: list[str] = []
    for m in _QUOTED_RE.finditer(text):
        t = m.group(1).strip()
        if len(t) > 25 or "." in t or t.endswith(("다", "요")) or t in out or t in _SELF or t == "KIT":
            continue  # 발언 인용문 제외, 용어만
        out.append(t)
    for m in _ACRONYM_RE.finditer(text):
        if m.group(1) not in out and m.group(1).upper() != "KIT":
            out.append(m.group(1))
    return out[:6]


def extract_orgs(text: str) -> list[str]:
    out: list[str] = []
    for m in _ORG_RE.finditer(text):
        o = re.sub(r"(으로|에서|과|와|은|는|이|가|을|를|의|에|도|로)$", "", m.group(1))
        generic = re.fullmatch(r"(기술|공동|책임|선임|수석|연구|산하|출연)연구원", o)
        if o not in _SELF and not generic and o not in out:
            out.append(o)
    return out[:4]


def _kiwi_nouns(title: str) -> list[str] | None:
    """붙어 있는 명사(NNG/NNP/SL/SN) 연쇄를 하나의 명사구로. kiwi가 없으면 None."""
    try:
        from kiwipiepy import Kiwi
    except ImportError:
        return None
    global _KIWI
    if "_KIWI" not in globals():
        _KIWI = Kiwi()
    out, cur, end = [], "", -1
    for t in _KIWI.tokenize(title):
        if t.tag in ("NNG", "NNP", "SL", "SN", "SH"):
            if cur and t.start != end:
                out.append(cur)
                cur = ""
            cur, end = cur + t.form, t.start + t.len
        elif cur:
            out.append(cur)
            cur = ""
    return out + ([cur] if cur else [])


def title_keywords(title: str) -> list[str]:
    nouns = _kiwi_nouns(title)
    if nouns is not None:
        return [w for w in dict.fromkeys(nouns) if len(w) >= 2 and w not in STOPWORDS][:5]
    words = re.findall(r"[가-힣A-Za-z0-9·]{2,}", re.sub(r"[‘’'“”\"…,.!?()\[\]<>]", " ", title))
    # 조사 떼기는 4글자 이상만('고부가'가 '고부'로 잘리지 않게), 용언(…다·…한·…는)은 버린다
    words = [re.sub(r"(으로|에서|과|와|은|는|을|를|의|에|로)$", "", w) if len(w) > 3 else w for w in words]
    words = [w for w in words if not re.search(r"(다|한|는|된|할|인|던)$", w)]
    return [w for w in dict.fromkeys(words) if len(w) >= 2 and w not in STOPWORDS][:5]


def enrich(r: Release) -> Release:
    r.researchers = extract_researchers(r.text)
    r.terms = extract_terms(r.title + " " + r.text)
    r.orgs = extract_orgs(r.text)
    r.keywords = title_keywords(r.title)
    return r


def inst_name(r: Release) -> str:
    """그 보도자료가 쓴 기관명 — 기사도 대개 보도자료의 표기를 따른다."""
    return INST_NEW if INST_NEW in r.text or r.date.year >= 2026 else INST_OLD


def build_queries(r: Release) -> list[str]:
    """기사 제목은 바뀌어 나가므로 '기자가 바꾸기 어려운 것'(기관명·연구자·고유 용어)으로 검색한다."""
    inst = inst_name(r)
    kw = r.keywords
    qs: list[str] = []
    if kw:
        qs.append(f"{inst} {' '.join(kw[:2])}")
        qs.append(f"{INST_SHORT} {kw[0]}")
    for n in r.researchers[:1]:
        qs.append(f"{n} {inst}")
    for t in r.terms[:1]:
        qs.append(f"{t} {inst}" if len(t) < 6 else t)
    if r.orgs and kw:
        qs.append(f"{r.orgs[0]} {inst} {kw[0]}")
    qs.append(re.sub(r"\s+", " ", re.sub(r"[‘’'“”\"…·,.!?()\[\]<>]", " ", r.title)).strip())
    return list(dict.fromkeys(q for q in qs if q))[:MAX_QUERIES]


# ---------- 점수 ----------
def date_weight(days: int) -> float:
    if days < -WINDOW_BEFORE or days > WINDOW_AFTER:
        return 0.0
    return 1.0 if days <= 7 else 0.85 if days <= 30 else 0.7


def term_coverage(r: Release, text: str) -> float:
    strong = [t for t in (*r.terms, *r.orgs) if len(t) >= 2]
    strong_hit = any(t in text for t in strong)
    kws = r.keywords
    frac = sum(k in text for k in kws) / len(kws) if kws else 0.0
    return min(1.0, 0.5 * strong_hit + 0.5 * frac + (0.5 * frac if not strong else 0.0))


def score(text_sim: float, inst: float, person: float, term: float, days: int) -> float:
    base = W_TEXT * min(text_sim / TEXT_SIM_SATURATION, 1.0) + W_INST * inst + W_PERSON * person + W_TERM * term
    return round(base * date_weight(days), 4)


def decide(s: float, inst: float, person: float) -> str:
    # 기관명도 연구자명도 없는 기사는 내용이 비슷해도 확정하지 않는다(타 기관 유사 연구 오매칭 방지)
    if s >= THRESH_CONFIRM and (inst > 0 or person > 0):
        return "확정"
    return "검토" if s >= THRESH_REVIEW else "제외"


def _char_vecs(texts: Sequence[str]):  # type: ignore[no-untyped-def]
    from sklearn.feature_extraction.text import TfidfVectorizer

    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
    return vec.fit_transform(texts)


def score_release(r: Release, arts: Sequence[Article]) -> list[tuple[Article, float, str]]:
    """한 보도자료 후보 기사들을 점수화 → (기사, 점수, 판정)."""
    if not arts:
        return []
    from sklearn.metrics.pairwise import cosine_similarity

    rel = f"{r.title} {r.text[:600]}"
    texts = [f"{a.title} {a.description}" for a in arts]
    m = _char_vecs([rel, *texts])
    sims = cosine_similarity(m[0], m[1:])[0]
    out = []
    for a, t, sim in zip(arts, texts, sims, strict=True):
        inst = 1.0 if INST_RE.search(t) else 0.0
        person = 1.0 if any(n in t for n in r.researchers) else 0.0
        s = score(float(sim), inst, person, term_coverage(r, t), (a.pub - r.date).days)
        out.append((a, s, decide(s, inst, person)))
    return out


def resolve_conflicts(rows: list[tuple[str, str, float, str]]) -> list[tuple[str, str, float, str]]:
    """(release_id, article_key, score, status) — 한 기사가 여러 보도자료에 걸리면 최고점 하나에만 귀속."""
    best: dict[str, tuple[str, float]] = {}
    for rid, key, s, st in rows:
        if st != "제외" and (key not in best or s > best[key][1]):
            best[key] = (rid, s)
    return [(rid, key, s, st if st == "제외" or best[key][0] == rid else "제외") for rid, key, s, st in rows]


def media_grade_counts(grades: Sequence[str]) -> str:
    c = Counter(g or "미분류" for g in grades)
    return ", ".join(f"{g} {n}" for g, n in c.most_common())
