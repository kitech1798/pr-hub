from collect_site import parse_gallery_list, parse_press_body, parse_press_list

PRESS = """<table class="tstyle_list"><tbody><tr>
<td aria-label="번호">517</td>
<td class="txt_left" aria-label="제목"><a href='/keytalks/press_release/view/page/2/id/23010'>뇌 신경망 &#039;지능&#039; 분석</a></td>
<td aria-label="조회수">2,118</td><td aria-label="첨부파일"></td><td aria-label="작성일">2026.09.09</td></tr></tbody></table>"""

GALLERY = """<ul class="gallery_list type1"><li><a href="/keytalks/gallery/view/page/2/id/22775">
<i class="thumb"><img src="/_files/board/x/thumb/a.jpg"></i><p class="desc"><strong class="title">조직문화협의회</strong>
<span class="date"><strong class="label">작성일</strong> 2026/01/06</span><span class="hit"><strong class="label">조회수</strong> 109</span>
</p></a></li></ul>"""


def test_press_list_paged_links_and_fields():  # 2쪽부터 링크가 /view/page/N/id/ 형식(실측 — 0건 수집 버그)
    r = parse_press_list(PRESS)[0]
    assert (r["id"], r["date"], r["views"], r["title"]) == ("23010", "2026-09-09", 2118, "뇌 신경망 '지능' 분석")
    assert r["url"].endswith("/press_release/view/id/23010")


def test_gallery_list_fields():
    r = parse_gallery_list(GALLERY)[0]
    assert (r["id"], r["date"], r["views"]) == ("22775", "2026-01-06", 109)
    assert r["thumb"].startswith("https://www.kitox.re.kr/_files/")


def test_press_body_skips_title_and_reads_subtitle():
    html = ('<div class="board_view"><div class="contents paragraph"><p>KIT, 유망기술 공개</p>'
            '<p>- 5개 분야 소개 -</p><p>□ 국가독성과학연구소(소장 허정두)는</p><img src="/_files/b/1.jpg"></div></div>')
    sub, body, thumb = parse_press_body(html, "KIT, 유망기술 공개")
    assert sub == "- 5개 분야 소개 -" and body.startswith("□ 국가독성과학연구소") and thumb.endswith("/_files/b/1.jpg")


def test_press_body_title_subtitle_glued_in_one_block():  # 최근 글 실측 구조
    html = ('<div class="board_view"><div class="contents"><div>KIT, 유망기술 공개 - 5개 분야 소개… 협력 모색 - '
            '□ 국가독성과학연구소는</div></div></div>')
    sub, body, _ = parse_press_body(html, "KIT, 유망기술 공개")
    assert sub == "- 5개 분야 소개… 협력 모색 -" and body.startswith("□ 국가독성과학연구소")


def test_press_body_inside_table_with_hwp_spacing():  # 한글 변환본: 표 안 본문 + 글자 사이 공백
    html = ('<div class="board_view"><div class="contents"><p>도파민 유사 DA-HA의 ‘저독성’ 확인해</p><table><tr><td>'
            '- 치료제 대체 기대 - 안 전성평가연구소 (KIT) 는 우동호 박사가</td></tr></table></div></div>')
    sub, body, thumb = parse_press_body(html, "도파민 유사 DA-HA의 ‘저독성’ 확인해")
    assert sub == "- 치료제 대체 기대 -" and "우동호" in body and thumb is None


def test_press_body_missing():
    assert parse_press_body("<html></html>") == ("", "", None)
