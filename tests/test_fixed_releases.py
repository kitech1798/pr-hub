"""보도자료 고정값 — 홈페이지 누락분 추가·날짜 정정이 수집기 저장 때마다 살아남는가."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import common as c  # noqa: E402

FIXED = [
    {"id": "14426", "배포일": "2026-10-19", "제목": "자원안보", "주요내용": "", "사유": "날짜 정정"},
    {"id": "9202603051", "배포일": "2026-03-05", "제목": "폐플라스틱", "주요내용": "요약", "사유": "누락"},
]


def homepage_row() -> dict[str, str]:
    return {"채널": "보도자료", "게시일": "2026-11-02", "제목": "자원안보(수집값)", "링크": "https://www.kitech.re.kr/x",
            "id": "14426", "조회수": "559"}


def test_fix_overrides_date_only_and_adds_missing_row() -> None:
    recs = {("보도자료", "14426"): homepage_row(), ("포토뉴스", "14426"): {"채널": "포토뉴스", "id": "14426", "게시일": "2026-11-02"}}
    c.apply_fixed_releases(recs, FIXED)
    r = recs[("보도자료", "14426")]
    assert (r["게시일"], r["제목"], r["조회수"]) == ("2026-10-19", "자원안보(수집값)", "559")
    assert recs[("포토뉴스", "14426")]["게시일"] == "2026-11-02"  # 다른 채널의 같은 id는 건드리지 않음
    m = recs[("보도자료", "9202603051")]
    assert (m["링크"], m["주요내용"], m["비고"]) == ("", "요약", "누락")
    before = {k: dict(v) for k, v in recs.items()}
    c.apply_fixed_releases(recs, FIXED)
    assert recs == before  # 여러 번 적용해도 같다


def test_save_dataset_reapplies_after_collector_overwrite(tmp_path: Path) -> None:
    fixed = tmp_path / "fixed.csv"
    with fixed.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "배포일", "제목", "주요내용", "사유"])
        w.writeheader()
        w.writerows(FIXED)
    out = tmp_path / "ds.csv"
    c.save_dataset({("보도자료", "14426"): homepage_row()}, out, fixed)  # 수집기가 등록일로 다시 저장
    rows = {r["id"]: r for r in csv.DictReader(out.open(encoding="utf-8-sig"))}
    assert rows["14426"]["게시일"] == "2026-10-19" and "9202603051" in rows
    c.save_dataset(c.load_dataset(out), out, tmp_path / "없음.csv")  # 고정 파일이 없어도 저장은 된다
    assert len(c.load_dataset(out)) == 2
