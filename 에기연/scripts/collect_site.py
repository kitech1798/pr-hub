"""에기연(한국에너지기술연구원) 누리집 '에너지움' 보도자료·포토뉴스·기획기사 수집 (2023-01-01 이후만).

실행: python 에기연/scripts/collect_site.py [--only press|photo|feature]
출력: 에기연/data/press.json, photo.json, feature.json

- 세 게시판이 같은 목록 표(board_table: 번호·파일·제목·작성일·조회수)를 쓴다 → 파서 하나.
- 보도자료·기획기사는 본문에 그림이 없고 사진은 '다운로드' 첨부뿐이라 썸네일이 없다
  (첨부 링크는 내려받기 전용이라 화면에 걸면 수 MB를 받는다) → 화면은 그라데이션 자리표시.
- 포토뉴스는 본문 첫 그림(/attach/board/…)을 썸네일로 쓴다.
- 누리집 조회수는 쓰지 않는다: 2주 된 보도자료가 5.7만, 포토뉴스가 250만으로 수집 로봇 접속이
  섞인 값이다(2026-12-15 실측). 사람 조회로 오해될 숫자는 화면에 올리지 않는다.
- 목록은 최신순이지만 포토뉴스 첫 줄처럼 순서가 어긋난 글이 있어, '한 쪽 전체가 2023년 이전'일 때만 멈춘다.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kier_hub.text import clean_text  # noqa: E402

BASE = "https://energium.kier.re.kr"
SINCE = "2023-01-01"
BODY_CHARS = 1500
# 수집기 이름을 넣은 UA는 서버가 연결을 끊는다(2026-12-15 실측) → 일반 브라우저 UA
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
# kind → (메뉴 경로, 게시판 분류 번호)
BOARDS = {"press": ("sub040101", 2), "photo": ("sub040102", 7), "feature": ("sub040103", 6)}
MAX_PAGES = 80  # 안전장치: 1,000건 게시판도 50쪽


def get(session: requests.Session, url: str) -> str:
    for attempt in range(3):
        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            return r.text
        except requests.RequestException as e:
            if attempt == 2:
                raise
            print(f"  retry {attempt + 1}: {e}")
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("unreachable")


def _date(s: str) -> str:
    m = re.search(r"(20\d{2})[./-](\d{1,2})[./-](\d{1,2})", s)
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""


def list_url(kind: str, page: int) -> str:
    sub, cat = BOARDS[kind]
    return f"{BASE}/{sub}/articles/index/tableid/news/category/{cat}/page/{page}"


def parse_list(page_html: str, kind: str) -> list[dict]:
    sub, _ = BOARDS[kind]
    soup = BeautifulSoup(page_html, "html.parser")
    rows = []
    for tr in soup.select("table.board_table tbody tr"):
        a = tr.select_one(f'a[href*="/{sub}/articles/view/"]')
        d = tr.select_one("td.icon-date")
        if not a or not d:
            continue
        m = re.search(r"/id/(\d+)", a["href"])
        if not m:
            continue
        href = a["href"]
        rows.append({
            "id": m.group(1), "title": clean_text(a.get("title") or a.get_text(" ")),
            "date": _date(d.get_text()), "views": None, "thumb": None,
            "url": href if href.startswith("http") else BASE + href,
        })
    return rows


def _leaves(box) -> list[str]:  # type: ignore[no-untyped-def]
    blocks = ["p", "div", "td", "li"]
    leaves = [b for b in box.find_all(blocks) if not b.find(blocks)] or [box]
    return [t for t in (clean_text(b.get_text(" ")) for b in leaves) if t]


def parse_view(view_html: str) -> tuple[str, str, str | None]:
    """(부제, 본문 앞부분, 첫 그림 URL). 부제 = 본문 앞의 '- …' 줄들(보도자료 형식)."""
    soup = BeautifulSoup(view_html, "html.parser")
    box = soup.select_one(".board_view .view_content")
    if not box:
        return "", "", None
    img = box.select_one('img[src*="/attach/"]')
    thumb = None
    if img:
        src = img["src"]
        thumb = src if src.startswith("http") else BASE + src
    subs: list[str] = []
    body: list[str] = []
    for t in _leaves(box):
        if not body and t.startswith("-"):
            subs.append(t.strip("- ").strip())
        else:
            body.append(t)
    return " · ".join(s for s in subs if s), " ".join(body)[:BODY_CHARS], thumb


def collect(kind: str, s: requests.Session) -> list[dict]:
    out: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        rows = parse_list(get(s, list_url(kind, page)), kind)
        if not rows:
            break
        keep = [r for r in rows if r["date"] >= SINCE]
        out.extend(keep)
        print(f"[{kind}] page {page}: {len(rows)} rows, kept {len(keep)}")
        if not keep:
            break
        time.sleep(0.3)
    seen: set[str] = set()
    out = [r for r in out if not (r["id"] in seen or seen.add(r["id"]))]  # 쪽 경계 중복 제거
    for i, r in enumerate(out, 1):
        r["subtitle"], r["body"], thumb = parse_view(get(s, r["url"]))
        if kind == "photo":
            r["thumb"] = thumb
        if i % 25 == 0:
            print(f"  body {i}/{len(out)}")
        time.sleep(0.3)  # 기관 서버 예의
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(BOARDS))
    a = ap.parse_args()
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    s = requests.Session()
    s.headers.update(UA)
    for kind in BOARDS:
        if a.only and a.only != kind:
            continue
        rows = collect(kind, s)
        if not rows:
            raise SystemExit(f"✗ {kind}: 0건 — 누리집 구조가 바뀌었는지 확인(빈 파일로 덮어쓰지 않음)")
        (data / f"{kind}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{kind}] saved {len(rows)}")


if __name__ == "__main__":
    main()
