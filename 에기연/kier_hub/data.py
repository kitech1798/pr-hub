"""data/*.json → 화면이 쓰는 하나의 표(채널 통합) + 기사화 표.

계약(화면이 믿는 것):
- items 열: channel, id, date(Timestamp), title, summary, url, thumb, views(Int64|NA), search_text
- coverage 열: id, date, title, url, n_articles, n_media, first, review, articles(list[dict]), media(list[str])
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .text import clean_text, norm

CHANNELS = ("보도자료", "포토뉴스", "기획기사", "유튜브", "블로그")
FILES = {"보도자료": "press.json", "포토뉴스": "photo.json", "기획기사": "feature.json",
         "유튜브": "youtube.json", "블로그": "blog.json"}
SINCE = "2023-01-01"


@dataclass(frozen=True)
class Hub:
    items: pd.DataFrame
    coverage: pd.DataFrame
    meta: dict

    @property
    def as_of(self) -> str:
        return str(self.items["date"].max().date()) if len(self.items) else "-"


def _read(path: Path) -> list | dict:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _int_or_na(v: object) -> object:
    try:
        return int(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return pd.NA


def load(data_dir: Path) -> Hub:
    cov_raw = _read(data_dir / "coverage.json") or {}
    cov_by_id: dict = cov_raw.get("releases", {}) if isinstance(cov_raw, dict) else {}

    rows = []
    for ch, fname in FILES.items():
        for r in _read(data_dir / fname):  # type: ignore[union-attr]
            if r.get("date", "") < SINCE:
                continue  # 수집기가 거르지만 화면 계약으로 한 번 더 막는다
            summary = clean_text(r.get("subtitle") or r.get("summary") or "").lstrip("- ")
            extra = ""
            if ch == "보도자료" and r["id"] in cov_by_id:
                # 매체명으로도 찾히게: '뉴시스' 검색 → 뉴시스가 받아쓴 보도자료
                extra = " ".join(a["media"] for a in cov_by_id[r["id"]]["articles"])
            rows.append({
                "channel": ch, "id": r["id"], "date": r["date"], "title": clean_text(r["title"]),
                "summary": summary, "url": r["url"], "thumb": r.get("thumb"),
                "views": _int_or_na(r.get("views")),
                "kind": r.get("kind", ""),
                "search_title": norm(r["title"]),
                "search_text": norm(f"{summary} {r.get('body', '')} {extra}"),
            })
    items = pd.DataFrame(rows, columns=["channel", "id", "date", "title", "summary", "url", "thumb", "views",
                                        "kind", "search_title", "search_text"])
    items["date"] = pd.to_datetime(items["date"])
    items["views"] = items["views"].astype("Int64")
    items = items.sort_values(["date", "channel"], ascending=[False, True], ignore_index=True)

    press = items[items["channel"] == "보도자료"]
    cov_rows = []
    for _, p in press.iterrows():
        c = cov_by_id.get(p["id"])
        if c is None:
            continue  # 미수집 보도자료는 0건이 아니라 '없음' — 집계에서 뺀다
        arts = c["articles"]
        cov_rows.append({
            "id": p["id"], "date": p["date"], "title": p["title"], "url": p["url"],
            "n_articles": c["n_articles"], "n_media": c["n_media"], "first": c.get("first"),
            "review": c.get("review", 0), "articles": arts,
            "media": sorted({a["media"] for a in arts}),
            "search_title": p["search_title"], "search_text": p["search_text"],
        })
    coverage = pd.DataFrame(cov_rows, columns=["id", "date", "title", "url", "n_articles", "n_media", "first",
                                               "review", "articles", "media", "search_title", "search_text"])
    meta = cov_raw.get("meta", {}) if isinstance(cov_raw, dict) else {}
    return Hub(items, coverage, meta)


def media_table(coverage: pd.DataFrame) -> pd.DataFrame:
    """매체별: 보도한 보도자료 수(한 보도자료에 같은 매체 기사 여러 건은 1로) · 기사 수."""
    rec: dict[str, list[int]] = {}
    for arts in coverage["articles"]:
        seen: set[str] = set()
        for a in arts:
            r = rec.setdefault(a["media"], [0, 0])
            r[1] += 1
            if a["media"] not in seen:
                r[0] += 1
                seen.add(a["media"])
    df = pd.DataFrame([(m, a, b) for m, (a, b) in rec.items()], columns=["media", "releases", "articles"])
    return df.sort_values(["releases", "articles", "media"], ascending=[False, False, True], ignore_index=True)
