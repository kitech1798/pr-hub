"""화학연 누리집 보도자료·포토뉴스 수집 (2023-01-01 이후만).

실행: python 화학연/scripts/collect_site.py
출력: 화학연/data/press.json, 화학연/data/photo.json

왜 이렇게 하나
- 목록은 pageUnit=100 으로 받아 요청 수를 줄인다(650건 → 7회).
- 목록이 최신순이므로 2023년 이전 글이 나오면 그 쪽에서 멈춘다(불필요한 요청 0).
- 본문은 검색용으로 앞부분만 저장한다(저장소 비대 방지).
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from krict_hub.text import clean_text  # noqa: E402

BASE = "https://www.krict.re.kr"
BOARDS = {"press": "BBSMSTR_000000000687", "photo": "BBSMSTR_000000000686"}
SINCE = "2023-01-01"
BODY_CHARS = 1500
UA = {"User-Agent": "Mozilla/5.0 (KRICT-hub sample collector)"}


def get(session: requests.Session, url: str, **params) -> str:
    for attempt in range(3):
        try:
            r = session.get(url, params=params, timeout=30)
            r.raise_for_status()
            return r.text
        except requests.RequestException as e:  # 재시도 후에도 실패하면 명시적으로 터뜨린다
            if attempt == 2:
                raise
            print(f"  retry {attempt + 1}: {e}")
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("unreachable")


def parse_list(page_html: str, board: str) -> list[dict]:
    soup = BeautifulSoup(page_html, "html.parser")
    items = []
    for a in soup.select(f'a[href*="/bbs/{board}/view.do?nttId="]'):
        tit = a.select_one(".tit")
        date = a.select_one(".regDate")
        if not tit or not date:
            continue
        ntt = re.search(r"nttId=([\w]+)", a["href"]).group(1)
        img = a.select_one("img.card-img-top")
        hit = a.select_one(".hit")
        items.append({
            "id": ntt,
            "title": clean_text(tit.get_text(" ")),
            "date": re.search(r"\d{4}-\d{2}-\d{2}", date.get_text()).group(0),
            "views": int(re.sub(r"\D", "", hit.get_text()) or 0) if hit else None,
            "thumb": BASE + img["src"] if img and img.get("src", "").startswith("/") else None,
            "url": f"{BASE}/bbs/{board}/view.do?nttId={ntt}",
        })
    return items


def parse_body(view_html: str) -> tuple[str, str]:
    """(부제 요약, 본문 앞부분) 반환."""
    soup = BeautifulSoup(view_html, "html.parser")
    box = soup.select_one(".bbs--view--content")
    if not box:
        return "", ""
    # <p> 로 짠 글과 <div> 로 짠 글이 섞여 있다(2023~2026 5건 실측) → 태그 대신 줄 단위로 읽는다
    for br in box.find_all("br"):
        br.replace_with("\n")
    # 줄은 '블록(p/div 중 안에 블록이 없는 것)'과 <br> 로만 나눈다 — <b>·<span> 같은 인라인 태그에서 끊으면
    # '- 정확도 <b>45%</b> 향상' 부제가 조각나 버린다
    leaves = [b for b in box.find_all(["p", "div"]) if not b.find(["p", "div"])] or [box]
    paras = [clean_text(t) for b in leaves for t in b.get_text("").split("\n")]
    paras = [p for p in paras if p]
    if paras and paras[0].startswith("-"):  # 부제 여러 줄을 하나로
        k = next((i for i, t in enumerate(paras) if not t.startswith("-")), len(paras))
        paras = [" ".join(paras[:k])] + paras[k:]
    subtitle = paras[0] if paras and paras[0].startswith("-") else ""
    body = " ".join(paras[1:] if subtitle else paras)
    return subtitle, body[:BODY_CHARS]


def collect(kind: str, with_body: bool) -> list[dict]:
    board = BOARDS[kind]
    s = requests.Session()
    s.headers.update(UA)
    out: list[dict] = []
    page = 1
    while True:
        rows = parse_list(get(s, f"{BASE}/bbs/{board}/list.do", pageIndex=page, pageUnit=100), board)
        if not rows:
            break
        keep = [r for r in rows if r["date"] >= SINCE]
        out.extend(keep)
        print(f"[{kind}] page {page}: {len(rows)} rows, kept {len(keep)}")
        if len(keep) < len(rows):
            break
        page += 1
    if with_body:
        for i, r in enumerate(out, 1):
            r["subtitle"], r["body"] = parse_body(get(s, r["url"]))
            if i % 25 == 0:
                print(f"  body {i}/{len(out)}")
            time.sleep(0.3)  # 기관 서버 예의
    return out


def main() -> None:
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    for kind in ("press", "photo"):
        rows = collect(kind, with_body=(kind == "press"))
        (data / f"{kind}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{kind}] saved {len(rows)}")


if __name__ == "__main__":
    main()
