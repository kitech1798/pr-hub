"""독성연(국가독성과학연구소) 누리집 보도자료·갤러리 수집 (2023-01-01 이후만).

실행: python 독성연/scripts/collect_site.py
출력: 독성연/data/press.json, 독성연/data/photo.json

- 보도자료 목록은 표(제목·조회수·날짜)라 썸네일이 없다 → 상세 페이지 첫 본문 이미지를 썸네일로 쓴다.
- 갤러리 목록은 카드(썸네일·분류·날짜·조회수)라 목록만으로 충분하다.
- 목록이 최신순이므로 2023년 이전 글이 나오면 그 쪽에서 멈춘다.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kit_hub.text import clean_text  # noqa: E402

BASE = "https://www.kitox.re.kr"
SINCE = "2023-01-01"
BODY_CHARS = 1500
UA = {"User-Agent": "Mozilla/5.0 (KIT-hub sample collector)"}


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


def _int(s: str) -> int | None:
    d = re.sub(r"\D", "", s or "")
    return int(d) if d else None


def parse_press_list(page_html: str) -> list[dict]:
    soup = BeautifulSoup(page_html, "html.parser")
    rows = []
    for tr in soup.select("table.tstyle_list tbody tr"):
        a = tr.select_one('a[href*="/press_release/view/"]')
        if not a:
            continue
        cells = {td.get("aria-label", ""): td for td in tr.find_all("td")}
        nid = re.search(r"/id/(\d+)", a["href"]).group(1)
        rows.append({
            "id": nid, "title": clean_text(a.get_text(" ")),
            "date": _date(cells["작성일"].get_text()) if "작성일" in cells else "",
            "views": _int(cells["조회수"].get_text()) if "조회수" in cells else None,
            "thumb": None, "url": f"{BASE}/keytalks/press_release/view/id/{nid}",
        })
    return rows


def parse_gallery_list(page_html: str) -> list[dict]:
    soup = BeautifulSoup(page_html, "html.parser")
    rows = []
    for li in soup.select("ul.gallery_list li"):
        a = li.select_one('a[href*="/gallery/view/"]')
        if not a:
            continue
        nid = re.search(r"/id/(\d+)", a["href"]).group(1)
        img = li.select_one("img")
        hit = li.select_one(".hit")
        rows.append({
            "id": nid, "title": clean_text(li.select_one(".title").get_text(" ")),
            "date": _date(li.select_one(".date").get_text()),
            "views": _int(hit.get_text()) if hit else None,
            "thumb": BASE + img["src"] if img and img.get("src", "").startswith("/") else None,
            "url": f"{BASE}/keytalks/gallery/view/id/{nid}",
        })
    return rows


_BLOCKS = ["p", "div", "td", "li"]
_SUB_RE = re.compile(r"^((?:\s*-\s[^□○ㅇ]*?\s-)+|\s*-\s[^□○ㅇ]*?(?=\s[□○ㅇ]))")


def _strip_title(text: str, title: str) -> str:
    """본문 앞의 제목 반복을 지운다. 한글 변환본은 '안 전성평가연구소'처럼 글자 사이 공백이 끼므로
    제목 글자 사이에 공백이 있어도 맞도록 비교한다."""
    chars = [re.escape(c) for c in title if not c.isspace()]
    if not chars:
        return text
    m = re.match(r"\s*" + r"\s*".join(chars), text)
    return text[m.end():] if m else text


def parse_press_body(view_html: str, title: str = "") -> tuple[str, str, str | None]:
    """(부제, 본문 앞부분, 첫 이미지 URL)."""
    soup = BeautifulSoup(view_html, "html.parser")
    box = soup.select_one(".board_view .contents")
    if not box:
        return "", "", None
    img = box.select_one('img[src*="/_files/"]') or soup.select_one('.board_view img[src*="/_files/"]')
    thumb = (BASE + img["src"] if img["src"].startswith("/") else img["src"]) if img else None
    # 블록에는 표 칸(td)도 넣는다 — 한글(hwp)에서 옮긴 옛 글은 본문이 표 안에 있다(9건 실측)
    leaves = [b for b in box.find_all(_BLOCKS) if not b.find(_BLOCKS)] or [box]
    full = clean_text(" ".join(b.get_text(" ") for b in leaves))
    full = _strip_title(full, title).strip()
    # 최근 글은 제목·부제·본문이 한 블록에 붙어 있다 → 줄이 아니라 '- … -' 패턴으로 부제를 떼어낸다
    m = _SUB_RE.match(full)
    subtitle = clean_text(m.group(0)) if m else ""
    body = full[m.end():].strip() if m else full
    return subtitle, body[:BODY_CHARS], thumb


def collect(kind: str) -> list[dict]:
    s = requests.Session()
    s.headers.update(UA)
    board = "press_release" if kind == "press" else "gallery"
    parse = parse_press_list if kind == "press" else parse_gallery_list
    out: list[dict] = []
    page = 1
    while True:
        rows = parse(get(s, f"{BASE}/keytalks/{board}/index/page/{page}"))
        if not rows:
            break
        keep = [r for r in rows if r["date"] >= SINCE]
        out.extend(keep)
        print(f"[{kind}] page {page}: {len(rows)} rows, kept {len(keep)}")
        if len(keep) < len(rows):
            break
        page += 1
        time.sleep(0.3)
    if kind == "press":
        for i, r in enumerate(out, 1):
            r["subtitle"], r["body"], r["thumb"] = parse_press_body(get(s, r["url"]), r["title"])
            if i % 25 == 0:
                print(f"  body {i}/{len(out)}")
            time.sleep(0.3)  # 기관 서버 예의
    return out


def main() -> None:
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    for kind in ("press", "photo"):
        rows = collect(kind)
        (data / f"{kind}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{kind}] saved {len(rows)}")


if __name__ == "__main__":
    main()
