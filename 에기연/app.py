"""한국에너지기술연구원(KIER) 홍보허브 (샘플) — Streamlit 진입점.

실행(저장소 루트에서): python -m streamlit run 에기연/app.py --server.port 8604
  · Community Cloud 와 같은 조건(작업 디렉터리 = 저장소 루트)으로 돌리기 위해 루트에서 실행한다.
  · 에기연/.streamlit/config.toml 이 루트(KITECH 허브) 설정보다 우선한다 — KITECH 허브는 건드리지 않는다.
누가·왜: 홍보 담당자가 2023년 이후 에기연 발신물(보도자료·포토뉴스·기획기사·유튜브·블로그)과 기사화 결과를
한곳에서 '찾고'(검색) '비교'(기사화)한다. 성공조건: 검색어 하나로 5채널+기사 매체까지 찾힌다.
"""
from __future__ import annotations

import base64
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from kier_hub import data, search, ui  # noqa: E402

LOGO = HERE / "assets" / "kier_ci.png"
ICON = HERE / "assets" / "favicon.png"
PAGE = {"cov": 20, "arc": 24}

st.set_page_config(page_title="한국에너지기술연구원 홍보허브 (샘플)", page_icon=str(ICON), layout="wide",
                   initial_sidebar_state="collapsed")


def raw(markup: str) -> None:
    # st.html 은 내용을 격리 렌더링해 전역 CSS가 닿지 않는다(KITECH 허브에서 실측) — markdown 으로 넣는다
    st.markdown(markup, unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def logo_src() -> str:
    # 정적 파일 서빙 설정 없이 쓰려고 data URI 로 박는다(40KB)
    return "data:image/png;base64," + base64.b64encode(LOGO.read_bytes()).decode()


@st.cache_data(show_spinner="자료를 불러오는 중…")
def load_hub() -> data.Hub:
    return data.load(HERE / "data")


raw(ui.css())
# 인트로 자리는 항상 하나 — Streamlit 은 요소를 위치로 식별해서, 첫 실행에만 요소가 있으면
# 뒤의 st.tabs 가 새 위젯이 돼 탭이 첫 탭으로 튕긴다(KITECH 허브에서 실측한 버그).
first = not st.session_state.get("kh_intro_done", False)
raw(ui.intro_html().replace("app/static/kier_ci.png", logo_src()) if first else "<span></span>")
st.session_state["kh_intro_done"] = True

try:
    hub = load_hub()
except Exception as ex:  # 데이터 파일 손상 등 — 빈 화면 대신 이유를 보여준다
    raw(ui.header_html(logo_src(), "-"))
    st.error(f"자료를 읽지 못했습니다: {ex}")
    st.stop()

items_all, cov_all = hub.items, hub.coverage
YEARS = sorted(items_all["date"].dt.year.unique().tolist()) or [2023]

raw(ui.header_html(logo_src(), hub.as_of))

# ── 선언 띠 ─────────────────────────────────────────────
n_press, n_art = len(cov_all), int(cov_all["n_articles"].sum()) if len(cov_all) else 0
med_media = float(cov_all["n_media"].median()) if len(cov_all) else 0.0
raw(ui.hero_html(
    f"보도자료 <em>{n_press:,}건</em>이 기사 <em>{n_art:,}건</em>이 되었습니다",
    [("보도자료", ui.fmt(n_press), "건", False),
     ("확인된 기사", ui.fmt(n_art), "건", True),
     ("1건당 매체 수 중앙값", f"{med_media:.0f}", "곳", False),
     ("5개 채널 게시물", ui.fmt(len(items_all)), "건", False)],
    "2023년 1월 이후 한국에너지기술연구원이 낸 보도자료·포토뉴스·기획기사·유튜브·블로그와, 네이버 뉴스에서 찾은 보도자료별 기사를 한곳에 모았습니다."))

# ── 검색 (모든 탭에 공통 적용) ─────────────────────────────
c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
with c1:
    q = st.text_input("통합 검색", key="q", placeholder='제목·본문·기사 매체명  예) 수소, 연합뉴스, "암모니아 합성"',
                      help="여러 단어는 모두 포함(AND). 띄어쓰기·가운뎃점·대소문자 차이는 무시합니다. 따옴표로 묶으면 한 덩어리로 찾습니다.")
with c2:
    year = st.segmented_control("연도", ["전체", *map(str, YEARS)], default="전체", key="year")


def by_year(df: pd.DataFrame) -> pd.DataFrame:
    return df if year in (None, "전체") else df[df["date"].dt.year == int(year)]


items = search.search(by_year(items_all), q)
cov = search.search(by_year(cov_all), q)
if q.strip():
    counts = items["channel"].value_counts()
    parts = " · ".join(f"{ch} <b>{int(counts.get(ch, 0))}</b>" for ch in data.CHANNELS)
    raw(f'<p class="kh-status" role="status">‘{ui.e(q.strip())}’ 검색 결과 — {parts}</p>')
else:
    # 자리를 비워 두지 않으면 검색할 때만 요소가 하나 늘어 아래 st.tabs 가 첫 탭으로 튕긴다(실측)
    raw('<p class="kh-status" role="status"></p>')

tab_ov, tab_cov, tab_arc = st.tabs(["개요", "기사화 내역", "아카이브"])


def bar_fig(labels: list[str], values: list[int], hi: int, color: str, height: int, suffix: str) -> go.Figure:
    """가로 막대 — 위에서 hi개만 강조색, 나머지 회색. 값은 막대 끝에 직접 표기(축·격자 제거)."""
    colors = [color if i < hi else ui.GRAY_BAR for i in range(len(values))]
    fig = go.Figure(go.Bar(x=values[::-1], y=labels[::-1], orientation="h", marker_color=colors[::-1],
                           text=[f"{v:,}{suffix}" for v in values[::-1]], textposition="outside", cliponaxis=False,
                           textfont=dict(size=13, color=ui.INK), hovertemplate="%{y}<br>%{x:,}" + suffix + "<extra></extra>"))
    fig.update_layout(height=height, margin=dict(l=8, r=56, t=12, b=8), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(family="Pretendard Variable, Pretendard, sans-serif", size=13, color=ui.SUB),
                      xaxis=dict(visible=False), yaxis=dict(tickfont=dict(size=13, color=ui.INK), automargin=True),
                      bargap=0.35, showlegend=False)
    return fig


def short(t: str, n: int = 26) -> str:
    return t if len(t) <= n else t[: n - 1] + "…"


def more_button(key: str, shown: int, total: int) -> None:
    if shown < total:
        if st.button(f"더 보기  ({shown:,} / {total:,})", key=f"more_{key}", width="stretch"):
            st.session_state[f"n_{key}"] = shown + PAGE[key]
            st.rerun()


# ── 개요 ────────────────────────────────────────────────
with tab_ov:
    ch_n = items["channel"].value_counts()
    top_ch = ch_n.idxmax() if len(ch_n) else "블로그"  # 가장 많이 쓰는 채널을 데이터에서 고른다(고정 문구 금지)
    raw(ui.section("OVERVIEW · 한눈에",
                   f"게시물 {len(items):,}건 중 <em>{(ch_n.get(top_ch, 0) / max(len(items), 1)):.0%}</em>가 {top_ch}다",
                   "채널별 게시 수(검색·연도 필터 반영) · 마지막 칸은 보도자료가 만든 기사 수"))
    raw(ui.kpis([("보도자료", ui.fmt(ch_n.get("보도자료", 0)), "건", "누리집 보도자료 게시판"),
                 ("포토뉴스", ui.fmt(ch_n.get("포토뉴스", 0)), "건", "누리집 연구원 뉴스"),
                 ("기획기사", ui.fmt(ch_n.get("기획기사", 0)), "건", "누리집 기획기사"),
                 ("유튜브", ui.fmt(ch_n.get("유튜브", 0)), "편", "영상·쇼츠 @KIER1977"),
                 ("블로그", ui.fmt(ch_n.get("블로그", 0)), "건", "네이버 블로그 energium"),
                 ("확인된 기사", ui.fmt(cov["n_articles"].sum() if len(cov) else 0), "건", "보도자료 기사화(자동 확정)")],
                invert_last="blue"))

    if cov.empty:
        raw(ui.empty("조건에 맞는 보도자료가 없습니다", "검색어를 줄이거나 연도를 ‘전체’로 바꿔 보세요."))
    else:
        top = cov.sort_values(["n_articles", "date"], ascending=[False, False]).head(10)
        share = top["n_articles"].sum() / max(cov["n_articles"].sum(), 1)
        raw(ui.section("COVERAGE · 기사화 상위", f"상위 10건이 기사의 <em class='b'>{share:.0%}</em>를 차지한다",
                       "보도자료별 확인된 기사 수 상위 10건 · 막대 위 2개만 강조", blue=True))
        left, right = st.columns([2, 1], gap="medium")
        with left:
            st.plotly_chart(bar_fig([short(t) for t in top["title"]], top["n_articles"].tolist(), 2, ui.REACT, 420, "건"),
                            width="stretch", config={"displayModeBar": False})
        with right:
            best = top.iloc[0]
            raw(f'<div class="kh-card"><div class="k">가장 많이 실린 보도자료</div>'
                f'<div class="big">{int(best.n_articles):,}<small>건 · {int(best.n_media)}개 매체</small></div>'
                f'<a class="t" href="{ui.e(best.url)}" target="_blank" rel="noopener">{ui.e(best.title)}</a>'
                f'<p>게시 {best.date:%Y.%m.%d} · 1건당 매체 수 중앙값은 {cov["n_media"].median():.0f}곳입니다.</p></div>')
        kinds = top["title"].str.contains("협약|MOU|맞손|협력|개소|개최|체결", regex=True).sum()
        raw(ui.sowhat(f"상위 10건 중 {kinds}건이 협약·개소·행사형입니다. 기사 수로 성과를 비교할 땐 "
                      "연구성과 보도자료와 협약·행사 보도자료를 나눠 봐야 공정합니다."))

    raw(ui.section("CHANNELS · 최근 게시", "채널마다 가장 최근 글 3건", "막대는 연도별 게시 수, 남색 막대는 최근 연도"))
    raw(ui.channel_cards(items, YEARS, q))

# ── 기사화 내역 ──────────────────────────────────────────
with tab_cov:
    if cov.empty:
        raw(ui.section("COVERAGE · 기사화 내역", "조건에 맞는 보도자료가 없습니다", blue=True))
        raw(ui.empty("검색 결과 없음", "제목·본문·기사 매체명으로 찾습니다. 단어를 줄이거나 연도를 ‘전체’로 바꿔 보세요."))
    else:
        covered = (cov["n_articles"] > 0).mean()
        raw(ui.section("COVERAGE · 기사화 내역",
                       f"보도자료 1건이 평균 <em class='b'>{cov['n_media'].mean():.1f}개</em> 매체에 실렸다",
                       f"네이버 뉴스 검색 · 게시일 -14~+60일 · 자동 판정 '확정'만 집계 · 수집 {hub.meta.get('generated', '-')}",
                       blue=True))
        mt = data.media_table(cov)
        raw(ui.kpis([("대상 보도자료", ui.fmt(len(cov)), "건", "검색·연도 필터 반영"),
                     ("기사가 1건 이상", f"{covered:.0%}", "", f"{int((cov['n_articles'] > 0).sum())}건"),
                     ("보도한 매체", ui.fmt(len(mt)), "곳", "중복 제거"),
                     ("확인된 기사", ui.fmt(cov["n_articles"].sum()), "건", f"검토 대기 {int(cov['review'].sum()):,}건은 제외")],
                    invert_last="blue"))

        left, right = st.columns([2, 1], gap="medium")
        top_m = mt.head(12)
        with left:
            raw('<div class="kh-label blue" style="margin:20px 0 8px">MEDIA · 자주 받아 쓴 매체 12곳</div>')
            st.plotly_chart(bar_fig(top_m["media"].tolist(), top_m["releases"].tolist(), 3, ui.REACT, 440, "건"),
                            width="stretch", config={"displayModeBar": False})
        with right:
            m0 = top_m.iloc[0]
            raw(f'<div class="kh-label blue" style="margin:20px 0 8px">TOP MEDIA</div>'
                f'<div class="kh-card"><div class="k">가장 자주 실은 매체</div>'
                f'<div class="big">{int(m0.releases)}<small>건</small></div>'
                f'<p><b>{ui.e(m0.media)}</b>이(가) 보도자료 {len(cov):,}건 중 {int(m0.releases)}건({m0.releases / len(cov):.0%})을 기사로 썼습니다. '
                f'막대 값은 “그 매체가 다룬 보도자료 수”(같은 보도자료 기사 여러 건은 1건)입니다.</p></div>')

        raw(ui.sowhat("자동 판정입니다. 무작위 30건 표본 검수에서 28건이 맞았고(정밀도 하한 약 78%), 놓친 기사 비율(재현율)은 아직 재지 않았습니다. "
                      "에기연 누리집은 배포 뒤에 게시돼 첫 기사가 게시일보다 앞설 수 있어, 게시일 14일 전부터 찾습니다. "
                      "점수가 애매한 ‘검토 대기’ 기사는 빼고 셌으므로 실제 기사 수는 이보다 많을 수 있습니다.",
                      label="ALERT", alert=True))

        raw(ui.section("RELEASES · 보도자료별", "보도자료를 누르면 실린 기사 목록이 펼쳐집니다", blue=True))
        order = st.segmented_control("정렬", ["최신순", "기사 많은 순"], default="최신순", key="cov_sort")
        view = cov.sort_values(["n_articles", "date"], ascending=False) if order == "기사 많은 순" else \
            cov.sort_values("date", ascending=False)
        n = st.session_state.get("n_cov", PAGE["cov"])
        raw(ui.release_list(view.head(n), q))
        more_button("cov", min(n, len(view)), len(view))

# ── 아카이브 ────────────────────────────────────────────
with tab_arc:
    raw(ui.section("ARCHIVE · 전체 게시물", f"조건에 맞는 게시물 <em>{len(items):,}건</em>",
                   "썸네일을 누르면 원문이 새 창으로 열립니다 · 유튜브 게시일은 영상 페이지 기준"))
    a1, a2 = st.columns([3, 1], vertical_alignment="bottom")
    with a1:
        ch = st.pills("채널", ["전체", *data.CHANNELS], default="전체", key="arc_ch")
    with a2:
        sort = st.selectbox("정렬", ["관련도·최신순", "조회수 많은 순"], key="arc_sort",
                            help="조회수는 유튜브만 있습니다(블로그 비공개, 누리집 값은 자동 접속이 섞여 쓰지 않음). 나머지는 뒤로 갑니다.")
    arc = items if ch in (None, "전체") else items[items["channel"] == ch]
    if sort == "조회수 많은 순":
        arc = arc.sort_values("views", ascending=False, na_position="last")
    if arc.empty:
        raw(ui.empty("조건에 맞는 게시물이 없습니다", "채널을 ‘전체’로 바꾸거나 검색어를 줄여 보세요."))
    else:
        n = st.session_state.get("n_arc", PAGE["arc"])
        raw(ui.tiles(arc.head(n), q))
        more_button("arc", min(n, len(arc)), len(arc))

raw(ui.footer(hub.meta, {ch: int((items_all["channel"] == ch).sum()) for ch in data.CHANNELS}))
