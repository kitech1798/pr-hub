# 국가독성과학연구소(KIT) 홍보허브 (샘플)

2023-01-01 이후 독성연 보도자료·갤러리·유튜브·블로그와 **보도자료별 기사화 내역**을 한 화면에서 검색·비교한다.
화학연 허브(`화학연/`)와 같은 골격이고 수집기·검색어·디자인만 다르다. KITECH 허브와 무관. 정기 갱신 없음.

## 실행 (저장소 루트에서)
```powershell
python -m streamlit run 독성연/app.py --server.port 8603
python -m pytest -q 독성연/tests
```

## 다시 수집할 때 (선택)
```powershell
python 독성연/scripts/collect_site.py        # 보도자료·갤러리 (kitox.re.kr)
python 독성연/scripts/collect_channels.py    # 유튜브 @kit5424(정확한 게시일)·블로그 kitox8310
python 독성연/scripts/collect_coverage.py    # 기사화: 네이버 뉴스 API (블로그 도구·KITECH 성과분석과 한도 공유)
```

## 독성연만의 사정
- **기관명 변경**: 안전성평가연구소 → 국가독성과학연구소(2025). 기사 검색은 보도자료 본문에 쓰인 이름으로 한다.
- **'KIT'는 근거로 안 쓴다**: 금오공대 등도 쓰는 약칭이라 기사의 기관 확인은 한글 기관명·'독성연'(독성연구단 제외)·연구자명으로만 한다.
- **누리집 구조**: 목록 2쪽부터 링크가 `/view/page/N/id/` 형식, 옛 보도자료는 한글(hwp) 변환본이라 본문이 표 안에 있다.
  보도자료 목록엔 썸네일이 없어 상세 본문 첫 이미지를 쓴다(이미지 없는 글은 그라데이션 자리표시).

## 디자인 (페이퍼로지 문법 + KIT CI)
- 보라 `#5E4F9C`(Global Blue) = 독성연이 낸 것 / 노랑 `#F39200`(Best Yellow) = 언론이 받아 쓴 것.
- 노랑은 흰 바탕 글자 대비 2.35:1이라 채움에만, 글자는 호박색 `#8F5200`(6.2:1).
- 선언 띠 = 검정 + 주황 스포트라이트(페이퍼로지 선언 장의 원형), 바탕 미색 고정.

## 배포
`kit-hub` 브랜치를 Streamlit Community Cloud 별도 앱으로 연결. Main file path: `독성연/app.py`
