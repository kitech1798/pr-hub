from collect_site import parse_body

WRAP = '<div class="bbs--view--content">{}</div>'


def test_body_from_p_tags():
    sub, body = parse_body(WRAP.format("<p>- 부제1<br/>- 부제2</p><p>&nbsp;</p><p>□ 본문 첫 문단</p>"))
    assert sub == "- 부제1 - 부제2" and body.startswith("□ 본문")


def test_body_from_div_tags():  # 실측: 5건이 <div> 구조라 본문이 비었던 버그
    sub, body = parse_body(WRAP.format("<div>- 부제</div><div>□ 국내 연구진이</div><div>○ 김진철 박사</div>"))
    assert sub == "- 부제" and "김진철" in body


def test_missing_container():
    assert parse_body("<html></html>") == ("", "")


def test_inline_tags_do_not_split_subtitle():
    sub, _ = parse_body(WRAP.format("<p>- 정확도 <b>45%</b> 향상<br/>- 둘째</p><p>□ 본문</p>"))
    assert sub == "- 정확도 45% 향상 - 둘째"
