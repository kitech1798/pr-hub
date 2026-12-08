# 한국화학연구원 홍보허브 (샘플)

2023-01-01 이후 화학연 보도자료·포토뉴스·유튜브·블로그와 **보도자료별 기사화 내역**을 한 화면에서 검색·비교한다.
KITECH 홍보허브와 완전히 분리된 샘플이다. 정기 갱신 없음.

## 실행 (저장소 루트에서 — Community Cloud와 같은 조건)
```powershell
python -m streamlit run 화학연/app.py --server.port 8602
python -m pytest -q 화학연/tests
```

## 다시 수집할 때 (선택)
```powershell
python 화학연/scripts/collect_site.py        # 보도자료·포토뉴스 (약 2분)
python 화학연/scripts/collect_channels.py    # 유튜브(정확한 게시일)·블로그 (약 6분)
python 화학연/scripts/collect_coverage.py    # 기사화: 네이버 뉴스 API, 캐시 재사용
```
- API 키: `NCP_API_KEY_ID`/`NCP_API_KEY` 환경변수, 없으면 `교육/블로그/_publish/.env.naver`.
  일일 한도를 블로그 도구·KITECH 성과분석과 **공유**하므로 `--max-calls`(기본 4000)로 제한한다. 첫 전체 수집 802회.
- `raw/`(API·영상 날짜 캐시)는 git 제외.

## 구조
| 경로 | 역할 |
|---|---|
| `app.py` | 화면(개요 · 기사화 내역 · 아카이브, 상단 통합 검색) |
| `krict_hub/data.py` | json → 화면 계약(통합 표·기사화 표) |
| `krict_hub/search.py` | 표기 차이를 접는 AND 검색, 제목 우선 정렬, 하이라이트 |
| `krict_hub/coverage.py` | 보도자료↔기사 매칭(KITECH 성과분석 방식 이식) |
| `krict_hub/ui.py` | 디자인 토큰·HTML 조각(페이퍼로지 문법 + 화학연 CI) |
| `eval/` | 기사화 자동 판정 검수 기록 |
| `.streamlit/config.toml` | 이 앱 전용 라이트 테마(루트의 KITECH 설정보다 우선) |

## 기사화 숫자 읽는 법
- 네이버 뉴스 검색, 배포일 -3~+60일, 점수 0.55 이상 + 기관명·연구자명 확인된 기사만 '확정'으로 센다.
- 정밀도: 무작위 30건 검수 30건 일치(하한 약 90%). **재현율은 미측정** — '검토 대기'는 빼고 세므로 실제보다 적을 수 있다.
- 매체명: 네이버 언론사 정보 → KITECH 성과분석 매체 사전 → 원문 `og:site_name` 순(근거 있는 이름만).

## 배포
`krict-hub` 브랜치를 Streamlit Community Cloud에 별도 앱으로 연결한다(main 브랜치·KITECH 앱과 무관).
Main file path: `화학연/app.py`
