"""에기연 유튜브·네이버 블로그 수집 (2023-01-01 이후만).

실행: python 에기연/scripts/collect_channels.py [--only youtube|blog]
출력: 에기연/data/youtube.json, 에기연/data/blog.json

- 유튜브: yt-dlp --flat-playlist(영상 페이지를 돌지 않아 수십 초). 게시일은 YouTube가 주는
  '추정일'(approximate_date)이라 하루 이틀 어긋날 수 있다 — 화면에 그렇게 밝힌다.
- 블로그: 기존 KITECH 허브와 같은 PostTitleListAsync 목록 + 모바일 본문(요약·썸네일).
  블로그 조회수는 비공개라 수집하지 않는다(댓글 수만 공개).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote_plus

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kier_hub.text import clean_text  # noqa: E402

SINCE = "2023-01-01"
YT_TABS = {"영상": "https://www.youtube.com/@KIER1977/videos", "쇼츠": "https://www.youtube.com/@KIER1977/shorts"}
BLOG_ID = "energium"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36",
      "Accept-Language": "ko-KR,ko;q=0.9"}


# ---------- YouTube ----------
YT_DATE_CACHE = ROOT / "raw" / "yt_dates.json"


def _yt_date(entry: dict) -> str:
    if entry.get("upload_date"):
        d = entry["upload_date"]
        return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
    if entry.get("timestamp"):
        return datetime.fromtimestamp(entry["timestamp"], tz=timezone.utc).strftime("%Y-%m-%d")
    return ""


def _flat(url: str) -> list[dict]:
    cmd = [sys.executable, "-m", "yt_dlp", "-j", "--flat-playlist", "--skip-download", "--ignore-errors",
           "--extractor-args", "youtubetab:approximate_date", url]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=600)
    rows = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.startswith("{")]
    if not rows:
        raise RuntimeError(f"yt-dlp 목록 실패({proc.returncode}): {proc.stderr[-400:]}")
    return rows


def _exact_chunk(ids: list[str]) -> dict[str, dict]:
    cmd = [sys.executable, "-m", "yt_dlp", "--skip-download", "--ignore-errors", "--no-warnings",
           "--print", "%(id)s	%(upload_date)s	%(view_count)s	%(duration)s",
           *[f"https://www.youtube.com/watch?v={i}" for i in ids]]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=900)
    out = {}
    for ln in proc.stdout.splitlines():
        vid, d, v, dur = (ln.split("	") + ["", "", "", ""])[:4]
        if len(d) == 8 and d.isdigit():
            out[vid] = {"date": f"{d[:4]}-{d[4:6]}-{d[6:8]}", "views": int(v) if v.isdigit() else None,
                        "duration": int(float(dur)) if dur.replace(".", "").isdigit() else None}
    return out


def exact_meta(ids: list[str]) -> dict[str, dict]:
    """영상 페이지에서 정확한 게시일. 게시일은 바뀌지 않으므로 캐시하고, 조회수는 이번 값으로 쓴다."""
    from concurrent.futures import ThreadPoolExecutor

    cache = json.loads(YT_DATE_CACHE.read_text(encoding="utf-8")) if YT_DATE_CACHE.exists() else {}
    todo = [i for i in ids if i not in cache]
    chunks = [todo[k:k + 12] for k in range(0, len(todo), 12)]
    with ThreadPoolExecutor(max_workers=4) as ex:
        for got in ex.map(_exact_chunk, chunks):
            cache.update(got)
            print(f"  exact dates {len(cache)}")
    YT_DATE_CACHE.parent.mkdir(exist_ok=True)
    YT_DATE_CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return cache


def collect_youtube() -> list[dict]:
    """목록의 '추정일'은 'N년 전' 반올림이라 연 경계가 틀린다(2023-12-08에 몰림 확인).
    → 2022년 이후로 추정되는 영상과 날짜가 없는 쇼츠는 영상별 정확한 게시일로 다시 받는다."""
    entries: list[tuple[str, dict]] = []
    for kind, url in YT_TABS.items():
        rows = _flat(url)
        print(f"[youtube/{kind}] listed {len(rows)}")
        entries += [(kind, e) for e in rows]
    need = [e["id"] for _, e in entries if not _yt_date(e) or _yt_date(e) >= "2022-01-01"]
    exact = exact_meta(need)
    out: list[dict] = []
    for kind, e in entries:
        vid = e["id"]
        x = exact.get(vid)
        date = x["date"] if x else _yt_date(e)
        if not date or date < SINCE:
            continue
        out.append({
            "id": vid, "kind": kind, "title": clean_text(e.get("title")), "date": date,
            "views": e.get("view_count") if e.get("view_count") is not None else (x or {}).get("views"),
            "duration": e.get("duration") or (x or {}).get("duration"),
            "thumb": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "url": f"https://www.youtube.com/watch?v={vid}" if kind == "영상" else f"https://www.youtube.com/shorts/{vid}",
        })
    missing = [v for v in need if v not in exact]
    if missing:
        print(f"! 정확한 날짜를 못 받은 영상 {len(missing)}편 — 추정일 사용: {missing[:5]}")
    return out


# ---------- Blog ----------
_ITEM_RE = re.compile(r'\{[^{}]*"logNo"\s*:\s*"(\d+)"[^{}]*\}')
_FIELD_RE = re.compile(r'"([a-zA-Z]+)"\s*:\s*"([^"]*)"')


def parse_blog_date(s: str) -> str:
    m = re.match(r"\s*(20\d{2})\.\s*(\d{1,2})\.\s*(\d{1,2})", s)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    if re.match(r"\s*\d{1,2}:\d{2}", s) or "전" in s:  # 당일 글은 '3시간 전'·'10:23'
        return time.strftime("%Y-%m-%d")
    return ""


def parse_blog_listing(text: str) -> list[dict]:
    rows = []
    for m in _ITEM_RE.finditer(text):
        f = dict(_FIELD_RE.findall(m.group(0)))
        rows.append({
            "id": f["logNo"],
            "title": clean_text(unquote_plus(f.get("title", ""))),
            "date": parse_blog_date(unquote_plus(f.get("addDate", ""))),
            "comments": int(f["commentCount"]) if f.get("commentCount", "").isdigit() else None,
        })
    return rows


def collect_blog() -> list[dict]:
    s = requests.Session()
    s.headers.update(UA)
    out: list[dict] = []
    page = 1
    while True:
        r = s.get("https://blog.naver.com/PostTitleListAsync.naver",
                  params={"blogId": BLOG_ID, "currentPage": page, "countPerPage": 30,
                          "categoryNo": 0, "parentCategoryNo": 0, "viewdate": ""}, timeout=30)
        r.raise_for_status()
        rows = parse_blog_listing(r.text)
        if not rows:
            break
        keep = [x for x in rows if x["date"] >= SINCE]
        out.extend(keep)
        print(f"[blog] page {page}: {len(rows)} rows, kept {len(keep)}")
        if len(keep) < len(rows):
            break
        page += 1
        time.sleep(0.4)
    for i, x in enumerate(out, 1):
        x["url"] = f"https://blog.naver.com/{BLOG_ID}/{x['id']}"
        x["summary"], x["thumb"] = "", None
        try:
            r = s.get("https://m.blog.naver.com/PostView.naver",
                      params={"blogId": BLOG_ID, "logNo": x["id"]}, timeout=30)
            soup = BeautifulSoup(r.text, "html.parser")
            body = soup.select_one("div.se-main-container") or soup.select_one("div#postViewArea")
            if body:
                x["summary"] = clean_text(body.get_text(" "))[:300]
                img = body.find("img")
                if img:
                    x["thumb"] = img.get("data-lazy-src") or img.get("src")
        except requests.RequestException as e:  # 본문 실패는 요약만 비운다(목록 정보는 유효)
            print(f"  body fail {x['id']}: {e}")
        if i % 50 == 0:
            print(f"  body {i}/{len(out)}")
        time.sleep(0.3)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["youtube", "blog"])
    a = ap.parse_args()
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    jobs = {"youtube": collect_youtube, "blog": collect_blog}
    for name, fn in jobs.items():
        if a.only and a.only != name:
            continue
        rows = fn()
        (data / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{name}] saved {len(rows)}")


if __name__ == "__main__":
    main()
