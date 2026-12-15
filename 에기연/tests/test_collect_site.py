"""누리집 파서 — 에너지움 게시판 실제 마크업(2026-12-15 저장본)을 줄여 만든 고정 HTML로 시험한다."""
from collect_site import BASE, list_url, parse_list, parse_view

LIST = """<table class="base_table board_table"><caption>번호, 제목, 작성일, 조회수</caption><tbody>
<tr><td class="article_content center"> 424 </td><td class="article_content center"><img src="/_vendors/images/ext/jpg.gif"></td>
<td class="article_content subject paddingleft"><ul class="ellipsis_area"><li class="ellipsis">
<a href="/sub040101/articles/view/tableid/news/category/2/id/6822" title="석유 대신 이산화탄소로 하늘을 난다… 국산 촉매기술 주목">석유 대신 이산화탄소로 하늘을 난다… 국산…</a></li></ul></td>
<td class="article_content center icon-date">2026.11.30</td><td class="article_content center icon-hits">57,256</td></tr>
<tr><td class="article_content center"> 1 </td><td></td><td class="article_content subject"><a href="/sub040101/articles/view/tableid/news/category/2/id/10" title="옛 글">옛 글</a></td>
<td class="article_content center icon-date">2019.01.02</td><td class="article_content center icon-hits">9</td></tr>
</tbody></table>"""


def test_list_uses_full_title_attr_and_drops_views():
    rows = parse_list(LIST, "press")
    assert [r["id"] for r in rows] == ["6822", "10"]
    r = rows[0]
    assert r["title"] == "석유 대신 이산화탄소로 하늘을 난다… 국산 촉매기술 주목"  # 목록 글자는 잘려 있어 title 속성을 쓴다
    assert r["date"] == "2026-11-30" and r["url"] == BASE + "/sub040101/articles/view/tableid/news/category/2/id/6822"
    assert r["views"] is None  # 누리집 조회수는 자동 접속이 섞인 값이라 쓰지 않는다


def test_list_ignores_other_boards_links():
    assert parse_list(LIST, "photo") == []  # 포토뉴스 파서는 보도자료 링크를 줍지 않는다


def test_list_url_per_board():
    assert list_url("feature", 3).endswith("/sub040103/articles/index/tableid/news/category/6/page/3")


def test_view_splits_subtitles_from_body():
    html = ('<div class="board_view"><h2 class="th_stitle">t</h2><div class="view_content"><table><tr><td>'
            '<p>- 에너지연, 독자 촉매기술의 작동 원리 규명</p><p>- 생산성 약 4배 기대</p><p>&nbsp;</p>'
            '<p>■ 한국에너지기술연구원(이하 \'에너지연\') 천동현 박사 연구진이</p><p>■ 최근 항공산업에서는</p>'
            '</td></tr></table></div><div class="attach_area">첨부파일 다운로드</div></div>')
    sub, body, thumb = parse_view(html)
    assert sub == "에너지연, 독자 촉매기술의 작동 원리 규명 · 생산성 약 4배 기대"
    assert body.startswith("■ 한국에너지기술연구원") and "첨부파일" not in body
    assert thumb is None  # 보도자료는 본문 그림이 없다(사진은 다운로드 첨부뿐)


def test_view_takes_first_attach_image_for_photo():
    html = ('<div class="board_view"><div class="view_content"><p><img src="/attach/board/news/20240906/a.jpg"></p>'
            '<p>□ 한국에너지기술연구원은 창립 47주년 기념식을 열었다.</p></div></div>')
    sub, body, thumb = parse_view(html)
    assert sub == "" and body.startswith("□ 한국에너지기술연구원") and thumb == BASE + "/attach/board/news/20240906/a.jpg"


def test_view_without_box_is_empty_not_crash():
    assert parse_view("<html><body>점검 중</body></html>") == ("", "", None)
