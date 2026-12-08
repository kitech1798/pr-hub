"""화학연 보도자료 기사화 내역 수집 — 네이버 뉴스 검색 API(API HUB).

실행: python 화학연/scripts/collect_coverage.py [--limit N] [--max-calls 4000]
입력: 화학연/data/press.json (collect_site.py 결과)
출력: 화학연/data/coverage.json

- 키: 환경변수 NCP_API_KEY_ID / NCP_API_KEY, 없으면 교육/블로그/_publish/.env.naver 에서 읽는다
  (값은 출력·저장하지 않는다).
- 일일 호출 한도는 블로그 도구·KITECH 성과분석과 '공유'한다 → --max-calls 로 이 스크립트 몫을 제한.
- 응답은 raw/naver_cache/ 에 캐시(재실행 시 호출 0). raw/ 는 git 제외.
- 매체명: KITECH 성과분석 DB의 media_oid / media_domain 표를 읽기 전용으로 참조(근거 있는 매핑만).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from krict_hub import coverage as cv  # noqa: E402
from krict_hub.text import clean_text  # noqa: E402

EDU = ROOT.parents[1]  # …/교육
KEY_FILE = EDU / "블로그" / "_publish" / ".env.naver"
SIBLING_DB = EDU / "보도자료 성과분석" / "data" / "coverage.db"
CACHE = ROOT / "raw" / "naver_cache"
MEDIA_CACHE = ROOT / "raw" / "media_cache.json"
API_URL = "https://naverapihub.apigw.ntruss.com/search/v1/news"


def load_keys() -> tuple[str, str]:
    kid, key = os.getenv("NCP_API_KEY_ID", ""), os.getenv("NCP_API_KEY", "")
    if not (kid and key) and KEY_FILE.exists():
        env = dict(ln.split("=", 1) for ln in KEY_FILE.read_text(encoding="utf-8").splitlines() if "=" in ln)
        kid, key = env.get("NCP_API_KEY_ID", "").strip(), env.get("NCP_API_KEY", "").strip()
    if not (kid and key):
        sys.exit("✗ NCP_API_KEY_ID / NCP_API_KEY 가 없습니다.")
    return kid, key


class Naver:
    def __init__(self, kid: str, key: str, max_calls: int) -> None:
        self.h = {"X-NCP-APIGW-API-KEY-ID": kid, "X-NCP-APIGW-API-KEY": key}
        self.s = requests.Session()
        self.calls, self.max_calls = 0, max_calls
        CACHE.mkdir(parents=True, exist_ok=True)

    def search(self, q: str, start: int = 1) -> dict:
        p = {"query": q, "sort": "sim", "start": start, "display": 100}
        f = CACHE / (hashlib.sha1(json.dumps(p, ensure_ascii=False).encode()).hexdigest()[:16] + ".json")
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
        if self.calls >= self.max_calls:
            raise QuotaStop
        for attempt in range(3):
            try:
                r = self.s.get(API_URL, params=p, headers=self.h, timeout=10)
                self.calls += 1
                if r.status_code in (401, 403):
                    sys.exit(f"✗ API 인증 실패({r.status_code})")
                if r.status_code == 429:
                    raise QuotaStop
                r.raise_for_status()
                data = r.json()
                f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                time.sleep(0.12)
                return data
            except requests.RequestException as e:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
                print(f"  retry: {e}")
        raise RuntimeError


class QuotaStop(Exception):
    """이 실행의 호출 몫 소진 — 캐시가 남으므로 다시 실행하면 이어진다."""


def article_key(url: str) -> str:
    """기사 식별키. 쿼리스트링은 지우면 안 된다 — articleView.html?idxno=123 처럼
    쿼리가 기사 번호인 매체가 많아, 지우면 서로 다른 기사가 한 키로 합쳐진다(실제 발생한 버그)."""
    u = urlsplit(url.strip())
    q = "&".join(x for x in u.query.split("&") if x and not x.startswith(("utm_", "fbclid")))
    return f"{u.netloc.lower().removeprefix('www.')}{u.path.rstrip('/')}" + (f"?{q}" if q else "")


def _plain(s: str | None) -> str:
    # 네이버는 검색어를 <b>로 감싼다 — 공백 없이 지워야 '화학연 ,' 같은 틈이 안 생긴다
    return clean_text(re.sub(r"</?b>", "", s or ""))


def parse_items(payload: dict) -> list[cv.Article]:
    out = []
    for it in payload.get("items", []):
        try:
            pub = parsedate_to_datetime(it["pubDate"]).date()
        except (KeyError, TypeError, ValueError):
            continue
        link = it.get("link") or it.get("originallink", "")
        out.append(cv.Article(article_key(it.get("originallink") or link), _plain(it.get("title")),
                              _plain(it.get("description")), pub, link, it.get("originallink", "")))
    return out


class MediaBook:
    """기사 링크 → (매체명, 등급). 형제 프로젝트 DB를 읽기 전용으로 연다."""

    def __init__(self) -> None:
        self.oid: dict[str, str] = {}
        self.domain: dict[str, str] = {}
        self.grade: dict[str, str] = {}
        if SIBLING_DB.exists():
            c = sqlite3.connect(f"file:{SIBLING_DB.as_posix()}?mode=ro", uri=True)
            self.oid = dict(c.execute("select oid, name from media_oid where name<>''"))
            self.domain = dict(c.execute("select domain, name from media_domain where name<>''"))
            for m, g, _ in c.execute(
                "select media, media_grade, count(*) n from article where media<>'' and media_grade not in ('', '미분류') "
                "group by media, media_grade order by n"):
                self.grade[m] = g  # 최빈 등급이 마지막에 덮어쓴다
            c.close()
        self.cache: dict[str, str] = (json.loads(MEDIA_CACHE.read_text(encoding="utf-8"))
                                      if MEDIA_CACHE.exists() else {})
        self.web = requests.Session()
        self.web.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"

    @staticmethod
    def _domain(url: str) -> str:
        return re.sub(r"^(www\.|m\.|mobile\.|news\.)", "", urlsplit(url or "").netloc.lower())

    def _fetch_name(self, url: str, naver: bool) -> str:
        """근거 있는 이름만: 네이버 기사 → 언론사 로고 alt/작성자 메타, 원문 → og:site_name."""
        try:
            r = self.web.get(url, timeout=8)
            soup = BeautifulSoup(r.text, "html.parser")
        except requests.RequestException:
            return ""
        if naver:
            logo = soup.select_one("img.media_end_head_top_logo_img[alt]")
            meta = soup.find("meta", property="og:article:author")
            raw = (logo and logo["alt"]) or (meta and meta.get("content", "").split("|")[0]) or ""
        else:
            meta = soup.find("meta", property="og:site_name")
            raw = meta.get("content", "") if meta else ""
        return re.split(r"\s*[|:\-–—·]\s*", raw.strip())[0][:30] if raw else ""

    def resolve(self, a: cv.Article) -> tuple[str, str]:
        m = re.search(r"n\.news\.naver\.com/(?:mnews/)?article/(\d{3})/", a.link)
        dom = self._domain(a.originallink or a.link)
        name = (self.oid.get(m.group(1)) if m else None) or self.domain.get(dom) or self.cache.get(dom)
        if not name and m:
            name = self.oid[m.group(1)] = self._fetch_name(a.link, naver=True)
        if not name and a.originallink:
            name = self._fetch_name(a.originallink, naver=False)
        name = self.cache[dom] = name or dom or "미상"
        return name, self.grade.get(name, "미분류")

    def save(self) -> None:
        MEDIA_CACHE.write_text(json.dumps(self.cache, ensure_ascii=False, indent=0), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="앞에서 N건만(시험용)")
    ap.add_argument("--max-calls", type=int, default=4000)
    a = ap.parse_args()

    press = json.loads((ROOT / "data" / "press.json").read_text(encoding="utf-8"))
    if a.limit:
        press = press[: a.limit]
    api = Naver(*load_keys(), max_calls=a.max_calls)
    book = MediaBook()
    print(f"매체 사전: oid {len(book.oid)} · domain {len(book.domain)} · 등급 {len(book.grade)}")

    releases: dict[str, cv.Release] = {}
    cands: dict[str, dict[str, cv.Article]] = {}
    done = 0
    try:
        for p in press:
            r = cv.enrich(cv.Release(p["id"], p["title"], date.fromisoformat(p["date"]),
                                     f"{p.get('subtitle', '')} {p.get('body', '')}"))
            lo, hi = r.date - timedelta(days=cv.WINDOW_BEFORE), r.date + timedelta(days=cv.WINDOW_AFTER)
            pool: dict[str, cv.Article] = {}
            for q in cv.build_queries(r):
                for page in range(2):
                    arts = parse_items(api.search(q, start=1 + page * 100))
                    hits = [x for x in arts if lo <= x.pub <= hi]
                    pool.update({x.key: x for x in hits})
                    if len(arts) < 100 or not hits:
                        break
            releases[r.id], cands[r.id] = r, pool
            done += 1
            if done % 20 == 0:
                print(f"  {done}/{len(press)} · API {api.calls}회")
    except QuotaStop:
        print(f"! 호출 몫 소진 — {done}/{len(press)}건까지 처리. 다시 실행하면 캐시로 이어집니다.")

    scored: list[tuple[str, str, float, str]] = []
    art_by_key: dict[str, cv.Article] = {}
    for rid, pool in cands.items():
        for art, s, st in cv.score_release(releases[rid], list(pool.values())):
            scored.append((rid, art.key, s, st))
            art_by_key[art.key] = art
    scored = cv.resolve_conflicts(scored)

    out: dict[str, dict] = {}
    for rid, key, s, st in scored:
        if st == "제외":
            continue
        art = art_by_key[key]
        media, grade = book.resolve(art)
        rec = out.setdefault(rid, {"articles": [], "review": 0})
        if st == "검토":
            rec["review"] += 1
            continue
        rec["articles"].append({"title": art.title, "media": media, "grade": grade,
                                "date": art.pub.isoformat(), "url": art.link, "score": s})
    for rid in releases:
        rec = out.setdefault(rid, {"articles": [], "review": 0})
        rec["articles"].sort(key=lambda x: (x["date"], -x["score"]))
        rec["n_articles"] = len(rec["articles"])
        rec["n_media"] = len({x["media"] for x in rec["articles"]})
        rec["first"] = rec["articles"][0]["date"] if rec["articles"] else None

    book.save()
    meta = {"generated": datetime.now().strftime("%Y-%m-%d %H:%M"), "processed": done, "total": len(press),
            "api_calls": api.calls, "method": "네이버 뉴스 검색 API · 배포일 -3~+60일 · 자동 판정(확정만 집계)"}
    (ROOT / "data" / "coverage.json").write_text(
        json.dumps({"meta": meta, "releases": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    tot = sum(v["n_articles"] for v in out.values())
    print(f"저장: 보도자료 {len(out)}건 · 확정 기사 {tot}건 · 검토 {sum(v['review'] for v in out.values())}건 · API {api.calls}회")


if __name__ == "__main__":
    main()
