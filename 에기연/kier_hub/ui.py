"""화면 조각(HTML/CSS). 디자인 규칙 — 페이퍼로지 시각 문법 + 에기연(KIER) CI.

골격(모든 섹션 동일): 소라벨(영문·한글) → 결론 문장 제목 → 회색 부제(범위·출처) → 카드 3~5 → SO WHAT 띠.
색 의미(1:1, 다른 용도로 쓰지 않는다):
  남색 brand = 에기연이 '낸 것'(보도자료·채널 발행)  ← KIER CI 남색(받은 CI 이미지에서 추출 #1D2857)
  청록 react = 언론이 '받아 쓴 것'(기사화)            ← '에너지' 신호색. CI엔 보조색이 없어 남색과 겹치지 않는 색으로 골랐다
  청록 채움(#14B8A6)은 흰 바탕 글자 대비가 2.5:1이라 '채움'에만 쓰고, 글자는 진청록(REACT_INK)으로 쓴다.
  회색       = 비강조. 강조는 전체의 일부(막대 1~3개, KPI 1칸)만.
리듬: 선언 띠(밤 남색 + 청록 스포트라이트 + 한 문장 — 페이퍼로지 선언 장의 원형) 1곳, 나머지는 흰 정보 카드.
바탕 톤: 다른 기관 샘플(미색)과 구분되게 차가운 흰회색으로 고정.
"""
from __future__ import annotations

import html
from collections.abc import Iterable

import pandas as pd

from .search import highlight

BRAND, BRAND_INK = "#1D2857", "#1D2857"   # 채움용 / 글자용(흰 바탕 대비 14:1)
REACT, REACT_INK = "#14B8A6", "#0B6B60"   # 채움용 / 글자용(흰 바탕 대비 6.4:1)
GRAY_BAR = "#D3D8E2"
INK, SUB, MUTE = "#141A33", "#39405A", "#5A6178"
CH_ICON = {"보도자료": "PRESS", "포토뉴스": "PHOTO", "기획기사": "FEATURE", "유튜브": "VIDEO", "블로그": "BLOG"}

e = html.escape


def css() -> str:
    return f"""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css');
:root{{--bg:#F4F6FA;--s1:#FFFFFF;--s2:#EAEEF5;--ink:{INK};--sub:{SUB};--mute:{MUTE};--line:#E3E7EF;--line2:#CDD3DF;
 --brand:{BRAND};--brand-ink:{BRAND_INK};--react:{REACT};--react-ink:{REACT_INK};--night:#0D1330;
 --r:16px;--r-s:10px;--sh:0 1px 2px rgba(20,26,51,.04),0 6px 24px rgba(20,26,51,.05);--ease:cubic-bezier(.2,.7,.2,1);}}
html,body,[class*="st-"],.stApp,button,input,textarea,select{{font-family:'Pretendard Variable',Pretendard,-apple-system,BlinkMacSystemFont,system-ui,'Malgun Gothic',sans-serif !important;}}
.stApp{{background:var(--bg);color:var(--ink);}}
.block-container{{max-width:1180px;padding:20px 28px 64px !important;}}
[data-testid="stHeader"]{{background:transparent;height:0;}}
#MainMenu,footer,[data-testid="stToolbar"]{{visibility:hidden;}}
/* Streamlit 기본 CSS(p{{word-break:break-word}})가 더 구체적이라 !important로 한글 어절 단위 줄바꿈을 강제 */
.stApp :is(p,li,span,div,h1,h2,h3){{word-break:keep-all !important;overflow-wrap:anywhere;}}
a{{color:inherit;}}
mark{{background:rgba(20,184,166,.24);color:inherit;padding:0 2px;border-radius:3px;}}
:focus-visible{{outline:3px solid var(--react) !important;outline-offset:2px;border-radius:6px;}}

/* 탭 — 현재 탭만 남색 밑줄 */
.stTabs [data-baseweb="tab-list"]{{gap:28px;border-bottom:1px solid var(--line);}}
.stTabs [data-baseweb="tab"]{{height:52px;padding:0 2px;background:transparent;}}
.stTabs [data-baseweb="tab"] p{{font-size:16px !important;font-weight:600 !important;color:var(--mute);}}
.stTabs [aria-selected="true"] p{{color:var(--ink) !important;}}
.stTabs [data-baseweb="tab-highlight"]{{background:var(--brand) !important;height:3px;}}
[data-testid="stWidgetLabel"] p{{font-size:13px;font-weight:600;color:var(--mute);}}
div[data-baseweb="input"]{{border-radius:12px !important;}}
div[data-baseweb="input"] input{{font-size:16px !important;min-height:28px;}}
.stButton>button{{min-height:44px;border-radius:12px;font-weight:600;}}

/* 헤더 */
.kh-top{{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:6px 0 18px;}}
.kh-top img{{height:38px;width:auto;display:block;}}
.kh-top .who{{display:flex;align-items:center;gap:14px;}}
.kh-top .name{{white-space:nowrap;font-size:15px;font-weight:700;color:var(--ink);padding-left:14px;border-left:1px solid var(--line2);}}
.kh-top .meta{{font-size:13px;color:var(--mute);text-align:right;line-height:1.5;}}
.kh-tag{{white-space:nowrap;display:inline-block;font-size:12px;font-weight:700;letter-spacing:.06em;padding:3px 8px;border-radius:999px;background:var(--s2);color:var(--sub);}}

/* 선언 띠(페이퍼로지 '선언 장') — 어두운 바탕 + 광원 하나 + 한 문장 */
.kh-hero{{position:relative;overflow:hidden;border-radius:24px;background:var(--night);color:#fff;padding:52px 48px 44px;margin-bottom:28px;isolation:isolate;}}
.kh-hero:before{{content:"";position:absolute;right:-12%;top:-55%;width:70%;aspect-ratio:1;border-radius:50%;
  background:radial-gradient(circle,rgba(20,184,166,.50),rgba(64,96,200,.30) 45%,transparent 70%);filter:blur(10px);z-index:-1;}}
.kh-hero .dots{{position:absolute;right:48px;top:40px;opacity:.9;z-index:-1;}}
.kh-eyebrow{{font-size:12px;letter-spacing:.22em;font-weight:700;text-transform:uppercase;color:#5EEAD4;}}
.kh-hero h1{{margin:16px 0 0 !important;padding:0 !important;font-size:clamp(26px,3.4vw,39px) !important;line-height:1.3 !important;letter-spacing:-.02em !important;font-weight:700 !important;color:#fff !important;max-width:760px;}}
.kh-hero h1 em{{font-style:normal;color:#5EEAD4;}}
.kh-hero .nums{{display:flex;flex-wrap:wrap;gap:12px 48px;margin-top:32px;}}
.kh-hero .n b{{display:block;font-size:clamp(40px,6vw,61px);line-height:1;font-weight:800;letter-spacing:-.03em;font-variant-numeric:tabular-nums;}}
.kh-hero .n b small{{font-size:.36em;font-weight:500;margin-left:4px;color:#BCC4DC;}}
.kh-hero .n span{{display:block;margin-top:10px;font-size:14px;color:#BCC4DC;}}
.kh-hero .n.key b{{color:#5EEAD4;}}
.kh-hero p.lead{{margin:26px 0 0 !important;font-size:15px;line-height:1.7;color:#AEB7D0;max-width:680px;}}

/* 섹션 문법 */
.kh-sec{{margin:44px 0 18px;}}
.kh-label{{font-size:12px;letter-spacing:.18em;font-weight:700;color:var(--brand-ink);text-transform:uppercase;}}
.kh-label.blue{{color:var(--react-ink);}}
.kh-sec h2{{margin:10px 0 0 !important;padding:0 !important;font-size:clamp(22px,2.4vw,31px) !important;line-height:1.35 !important;font-weight:700 !important;letter-spacing:-.02em !important;color:var(--ink) !important;}}
.kh-sec h2 em{{font-style:normal;color:var(--brand-ink);}}
.kh-sec h2 em.b{{color:var(--react-ink);}}
.kh-sec p.sub{{margin:8px 0 0 !important;font-size:14px;color:var(--mute);line-height:1.6;}}

/* KPI 카드 행 — 마지막 한 칸만 반전 */
.kh-kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:16px;margin:8px 0 8px;}}
.kh-kpi{{background:var(--s1);border-radius:var(--r);padding:22px 22px 20px;box-shadow:var(--sh);}}
.kh-kpi .k{{font-size:13px;font-weight:600;color:var(--mute);}}
.kh-kpi .v{{margin-top:10px;font-size:39px;line-height:1;font-weight:800;letter-spacing:-.03em;font-variant-numeric:tabular-nums;color:var(--ink);}}
.kh-kpi .v small{{font-size:15px;font-weight:600;margin-left:3px;color:var(--mute);}}
.kh-kpi .d{{margin-top:10px;font-size:13px;color:var(--mute);line-height:1.5;}}
.kh-kpi.inv{{background:var(--react);}}
.kh-kpi.inv .k,.kh-kpi.inv .d,.kh-kpi.inv .v small{{color:#06312C;}}
.kh-kpi.inv .v{{color:#03201C;}}
.kh-kpi.inv.t{{background:var(--brand);}}
.kh-kpi.inv.t .k,.kh-kpi.inv.t .d,.kh-kpi.inv.t .v small{{color:#D6DCF0;}}
.kh-kpi.inv.t .v{{color:#fff;}}

/* 보조 카드 */
.kh-card{{background:var(--s1);border-radius:var(--r);padding:24px;box-shadow:var(--sh);height:100%;}}
.kh-card .k{{font-size:13px;font-weight:600;color:var(--mute);}}
.kh-card .big{{margin-top:12px;font-size:49px;line-height:1;font-weight:800;letter-spacing:-.03em;color:var(--react-ink);font-variant-numeric:tabular-nums;}}
.kh-card .big small{{font-size:17px;font-weight:600;color:var(--mute);margin-left:4px;}}
.kh-card p{{margin:12px 0 0 !important;font-size:14px;line-height:1.65;color:var(--sub);}}
.kh-card a.t{{display:block;margin-top:8px;font-size:15px;font-weight:600;line-height:1.5;color:var(--ink);text-decoration:none;}}
.kh-card a.t:hover{{text-decoration:underline;}}

/* SO WHAT 띠 — 섹션 끝 같은 자리 */
.kh-sowhat{{display:flex;gap:16px;align-items:baseline;margin:16px 0 0;padding:16px 20px;border-radius:var(--r-s);background:var(--s1);border-left:4px solid var(--brand);box-shadow:var(--sh);}}
.kh-sowhat.alert{{border-left-color:#D97706;}}
.kh-sowhat b{{flex:none;font-size:12px;letter-spacing:.16em;font-weight:800;color:var(--brand-ink);}}
.kh-sowhat.alert b{{color:#92400E;}}
.kh-sowhat span{{font-size:15px;line-height:1.65;color:var(--sub);}}

/* 채널 카드(최근 글) */
.kh-ch{{display:grid;grid-template-columns:repeat(auto-fit,minmax(196px,1fr));gap:16px;}}  /* 채널 5개가 데스크톱 한 줄에(250px이면 4+1로 꺾임) */
.kh-ch .c{{background:var(--s1);border-radius:var(--r);padding:20px;box-shadow:var(--sh);}}
.kh-ch .h{{display:flex;justify-content:space-between;align-items:baseline;}}
.kh-ch .h b{{font-size:16px;color:var(--ink);}}
.kh-ch .h span{{font-size:13px;color:var(--mute);font-variant-numeric:tabular-nums;}}
.kh-ch .yrs{{display:flex;gap:6px;align-items:flex-end;height:44px;margin:14px 0 6px;}}
.kh-ch .yrs i{{flex:1;background:var(--line2);border-radius:4px 4px 0 0;min-height:3px;}}
.kh-ch .yrs i.on{{background:var(--brand);}}
.kh-ch .yl{{display:flex;gap:6px;font-size:11px;color:var(--mute);}}
.kh-ch .yl span{{flex:1;text-align:center;}}
.kh-ch ul{{list-style:none;margin:14px 0 0;padding:0;}}
.kh-ch li{{padding:9px 0;border-top:1px solid var(--line);font-size:14px;line-height:1.5;}}
.kh-ch li a{{color:var(--ink);text-decoration:none;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}}
.kh-ch li a:hover{{text-decoration:underline;}}
.kh-ch li time{{display:block;font-size:12px;color:var(--mute);margin-top:2px;}}

/* 기사화 목록 — 네이티브 <details>(키보드·스크린리더 기본 지원) */
.kh-rel{{background:var(--s1);border-radius:var(--r-s);box-shadow:var(--sh);margin:0 0 10px;}}
.kh-rel summary{{list-style:none;cursor:pointer;display:grid;grid-template-columns:96px 1fr auto;gap:16px;align-items:center;padding:16px 20px;min-height:44px;}}
.kh-rel summary::-webkit-details-marker{{display:none;}}
.kh-rel summary time{{font-size:13px;color:var(--mute);font-variant-numeric:tabular-nums;}}
.kh-rel summary .t{{font-size:15px;font-weight:600;line-height:1.5;color:var(--ink);}}
.kh-rel summary .n{{display:flex;gap:8px;align-items:center;white-space:nowrap;}}
.kh-pill{{display:inline-flex;align-items:baseline;gap:3px;font-size:13px;font-weight:700;padding:5px 10px;border-radius:999px;background:var(--s2);color:var(--sub);font-variant-numeric:tabular-nums;}}
.kh-pill.b{{background:#D5F5EF;color:var(--react-ink);}}
.kh-pill.z{{background:transparent;color:var(--mute);font-weight:600;}}
.kh-rel summary:after{{content:"";width:8px;height:8px;border-right:2px solid var(--mute);border-bottom:2px solid var(--mute);transform:rotate(45deg);margin-left:6px;transition:transform .18s var(--ease);grid-column:3;justify-self:end;display:none;}}
.kh-rel[open] summary{{border-bottom:1px solid var(--line);}}
.kh-rel .body{{padding:8px 20px 16px 132px;}}
.kh-rel .src{{display:inline-block;margin:6px 0 10px;font-size:13px;color:var(--brand-ink);font-weight:600;text-decoration:none;}}
.kh-rel .src:hover{{text-decoration:underline;}}
.kh-rel table{{width:100%;border-collapse:collapse;font-size:14px;}}
.kh-rel th{{text-align:left;font-size:12px;font-weight:700;color:var(--mute);padding:6px 8px;border-bottom:1px solid var(--line2);}}
.kh-rel td{{padding:8px;border-bottom:1px solid var(--line);vertical-align:top;line-height:1.5;}}
.kh-rel td:first-child{{white-space:nowrap;color:var(--mute);font-variant-numeric:tabular-nums;width:92px;}}
.kh-rel td.m{{white-space:nowrap;color:var(--sub);font-weight:600;width:150px;}}
.kh-rel td a{{color:var(--ink);text-decoration:none;}}
.kh-rel td a:hover{{text-decoration:underline;}}

/* 아카이브 타일 */
.kh-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:18px;}}
.kh-tile{{display:flex;flex-direction:column;background:var(--s1);border-radius:var(--r);overflow:hidden;box-shadow:var(--sh);text-decoration:none !important;color:var(--ink) !important;transition:transform .18s var(--ease),box-shadow .18s var(--ease);}}
.kh-tile:hover{{transform:translateY(-2px);box-shadow:0 2px 4px rgba(20,26,51,.05),0 14px 32px rgba(20,26,51,.09);}}
.kh-tile .th{{aspect-ratio:16/9;background:linear-gradient(135deg,#E3E8F5,#D9F3EE);position:relative;overflow:hidden;}}
.kh-tile .th img{{width:100%;height:100%;object-fit:cover;display:block;}}
.kh-tile .th .ch{{position:absolute;left:12px;top:12px;font-size:11px;letter-spacing:.12em;font-weight:800;padding:4px 8px;border-radius:6px;background:rgba(13,19,48,.80);color:#fff;}}
.kh-tile .tx{{padding:14px 16px 16px;display:flex;flex-direction:column;gap:6px;flex:1;}}
.kh-tile .tt{{font-size:15px;font-weight:600;line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}}
.kh-tile .sm{{font-size:13px;line-height:1.6;color:var(--mute);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}}
.kh-tile .ft{{margin-top:auto;padding-top:6px;display:flex;justify-content:space-between;font-size:12px;color:var(--mute);font-variant-numeric:tabular-nums;}}

/* 상태 */
.kh-status{{font-size:14px;color:var(--sub);margin:4px 0 0;}}
.kh-status b{{color:var(--ink);}}
.kh-empty{{padding:48px 20px;text-align:center;border:1px dashed var(--line2);border-radius:var(--r);background:var(--s1);}}
.kh-empty b{{display:block;font-size:17px;color:var(--ink);}}
.kh-empty span{{display:block;margin-top:8px;font-size:14px;color:var(--mute);line-height:1.6;}}
.kh-foot{{margin-top:72px;padding-top:24px;border-top:1px solid var(--line);display:flex;flex-wrap:wrap;gap:10px 32px;justify-content:space-between;font-size:13px;line-height:1.7;color:var(--mute);}}
.kh-foot b{{color:var(--sub);}}
div[data-testid="stPlotlyChart"]{{background:var(--s1);border-radius:var(--r);box-shadow:var(--sh);padding:8px 8px 0;}}

/* 인트로 — CI가 서고, 'E' 심벌의 가로 줄을 닮은 청록 선이 한 번 그어진다. 1회, 2.6초, 화면을 막지 않는다 */
.kh-intro{{position:fixed;inset:0;z-index:999999;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;pointer-events:none;animation:kh-out .5s ease-in 2.2s forwards;}}
.kh-intro img{{width:min(300px,56vw);display:block;opacity:0;transform:translateY(14px) scale(.98);animation:kh-in .7s var(--ease) .15s forwards;}}
.kh-intro .nm{{margin-top:26px;font-size:clamp(18px,2.4vw,24px);font-weight:600;letter-spacing:.08em;color:var(--sub);opacity:0;animation:kh-in .6s var(--ease) .9s forwards;}}
.kh-intro .lw{{position:relative;}}
.kh-intro img{{width:min(420px,72vw);}}
.kh-intro .line{{display:block;height:3px;margin-top:18px;border-radius:2px;background:var(--react);transform:scaleX(0);transform-origin:left;animation:kh-line .7s var(--ease) .75s forwards;}}
@keyframes kh-in{{to{{opacity:1;transform:none}}}}
@keyframes kh-line{{to{{transform:scaleX(1)}}}}
@keyframes kh-out{{to{{opacity:0;visibility:hidden}}}}

@media (max-width:720px){{
  .block-container{{padding:12px 16px 48px !important;}}
  .kh-hero{{padding:36px 24px 30px;border-radius:18px;}}
  .kh-hero .dots{{display:none;}}
  .kh-top .meta{{display:none;}}
  .kh-top img{{height:26px;}}  /* KIER CI는 가로로 길어(6.3:1) 모바일에서 홍보허브·SAMPLE이 꺾인다 */
  .kh-top .who{{gap:10px;}}
  .kh-top .name{{padding-left:10px;font-size:14px;}}
  .kh-rel summary{{grid-template-columns:1fr;gap:6px;}}
  .kh-rel .body{{padding:8px 16px 14px;}}
  .kh-rel td.m{{width:auto;}}
}}
@media (prefers-reduced-motion: reduce){{
  .kh-intro{{display:none !important;}}
  .kh-tile{{transition:none;}}
}}
</style>"""


def intro_html() -> str:
    # 로고가 서고, CI 'E' 심벌의 가로 줄을 닮은 청록 선이 한 번 그어진다. 1회만.
    return ('<div class="kh-intro" aria-hidden="true"><div class="lw"><img src="app/static/kier_ci.png" alt="">'
            '<i class="line"></i></div><div class="nm">한국에너지기술연구원 홍보허브</div></div>')


def header_html(logo_src: str, as_of: str) -> str:
    return (f'<header class="kh-top"><div class="who"><img src="{e(logo_src)}" alt="한국에너지기술연구원 KIER">'
            f'<span class="name">홍보허브</span><span class="kh-tag">SAMPLE</span></div>'
            f'<div class="meta">2023.1 이후 공개 자료<br>최신 게시 {e(as_of)}</div></header>')


def _dots_svg() -> str:
    # CI 'E' 심벌의 가로 줄 세 개 — 광원 반대편 균형용, 정적
    return ('<svg class="dots" width="132" height="96" viewBox="0 0 132 96" aria-hidden="true">'
            '<rect x="0" y="6" width="132" height="14" rx="7" fill="#14B8A6" opacity=".9"/>'
            '<rect x="26" y="41" width="106" height="14" rx="7" fill="#14B8A6" opacity=".55"/>'
            '<rect x="0" y="76" width="132" height="14" rx="7" fill="#14B8A6" opacity=".3"/></svg>')


def hero_html(sentence: str, nums: Iterable[tuple[str, str, str, bool]], lead: str) -> str:
    """sentence 는 <em> 을 쓸 수 있는 신뢰된 마크업(호출부에서 숫자만 넣는다)."""
    ns = "".join(f'<div class="n{" key" if key else ""}"><b>{e(v)}<small>{e(u)}</small></b><span>{e(k)}</span></div>'
                 for k, v, u, key in nums)
    return (f'<section class="kh-hero">{_dots_svg()}<div class="kh-eyebrow">KIER PR HUB · 2023 — 2026</div>'
            f'<h1>{sentence}</h1><div class="nums">{ns}</div><p class="lead">{e(lead)}</p></section>')


def section(label: str, title: str, sub: str = "", blue: bool = False) -> str:
    """title 은 <em> 허용 마크업(호출부 숫자만)."""
    return (f'<div class="kh-sec"><div class="kh-label{" blue" if blue else ""}">{e(label)}</div>'
            f'<h2>{title}</h2>{f"<p class=sub>{e(sub)}</p>" if sub else ""}</div>')


def kpis(cards: Iterable[tuple[str, str, str, str]], invert_last: str = "") -> str:
    """cards: (라벨, 값, 단위, 설명). invert_last: '' | 'blue' | 'teal' — 마지막 한 칸만 반전."""
    cards = list(cards)
    out = []
    for i, (k, v, u, d) in enumerate(cards):
        inv = invert_last and i == len(cards) - 1
        cls = "kh-kpi" + (" inv" if inv else "") + (" t" if inv and invert_last == "teal" else "")
        out.append(f'<div class="{cls}"><div class="k">{e(k)}</div><div class="v">{e(v)}<small>{e(u)}</small></div>'
                   f'<div class="d">{e(d)}</div></div>')
    return f'<div class="kh-kpis">{"".join(out)}</div>'


def sowhat(text: str, label: str = "SO WHAT", alert: bool = False) -> str:
    return f'<div class="kh-sowhat{" alert" if alert else ""}"><b>{e(label)}</b><span>{e(text)}</span></div>'


def empty(title: str, hint: str) -> str:
    return f'<div class="kh-empty" role="status"><b>{e(title)}</b><span>{e(hint)}</span></div>'


def fmt(n: float | int) -> str:
    return f"{int(round(n)):,}"


def channel_cards(items: pd.DataFrame, years: list[int], q: str) -> str:
    out = []
    for ch in CH_ICON:
        d = items[items["channel"] == ch]
        by_y = d["date"].dt.year.value_counts()
        peak = max([int(by_y.get(y, 0)) for y in years] + [1])
        bars = "".join(f'<i class="{"on" if y == years[-1] else ""}" style="height:{max(4, 44 * int(by_y.get(y, 0)) / peak):.0f}px" '
                       f'title="{y}년 {int(by_y.get(y, 0))}건"></i>' for y in years)
        labels = "".join(f"<span>{str(y)[2:]}</span>" for y in years)
        lis = "".join(f'<li><a href="{e(r.url)}" target="_blank" rel="noopener">{highlight(r.title, q)}</a>'
                      f'<time>{r.date:%Y.%m.%d}</time></li>' for r in d.head(3).itertuples())
        lis = lis or '<li style="color:var(--mute)">해당 글이 없습니다</li>'
        out.append(f'<div class="c"><div class="h"><b>{ch}</b><span>{len(d):,}건</span></div>'
                   f'<div class="yrs" aria-label="{ch} 연도별 게시 수">{bars}</div><div class="yl">{labels}</div>'
                   f'<ul>{lis}</ul></div>')
    return f'<div class="kh-ch">{"".join(out)}</div>'


def release_list(cov: pd.DataFrame, q: str, open_first: bool = False) -> str:
    out = []
    for i, r in enumerate(cov.itertuples()):
        if r.n_articles:
            pills = (f'<span class="kh-pill b">기사 {r.n_articles}</span>'
                     f'<span class="kh-pill">매체 {r.n_media}</span>')
            rows = "".join(f'<tr><td>{e(a["date"])}</td><td class="m">{e(a["media"])}</td>'
                           f'<td><a href="{e(a["url"])}" target="_blank" rel="noopener">{highlight(a["title"], q)}</a></td></tr>'
                           for a in r.articles)
            table = f'<table><thead><tr><th>게재일</th><th>매체</th><th>기사 제목</th></tr></thead><tbody>{rows}</tbody></table>'
        else:
            pills = '<span class="kh-pill z">확인된 기사 없음</span>'
            table = '<p style="margin:4px 0 0;font-size:14px;color:var(--mute)">게시일 -14~+60일 안에서 자동 확정된 기사가 없습니다. 검토 대기 기사가 있으면 집계에서 빠져 있습니다.</p>'
        rev = f' · 검토 대기 {r.review}건 제외' if r.review else ""
        first = f"첫 기사 {r.first}{rev}" if r.first else rev.lstrip(" ·")
        out.append(
            f'<details class="kh-rel"{" open" if open_first and i == 0 else ""}><summary><time>{r.date:%Y.%m.%d}</time>'
            f'<span class="t">{highlight(r.title, q)}</span><span class="n">{pills}</span></summary>'
            f'<div class="body"><a class="src" href="{e(r.url)}" target="_blank" rel="noopener">보도자료 원문 보기 ↗</a>'
            f'{f"<span style=font-size:13px;color:var(--mute);margin-left:12px>{e(first)}</span>" if first else ""}'
            f'{table}</div></details>')
    return "".join(out)


def tiles(items: pd.DataFrame, q: str) -> str:
    out = []
    for r in items.itertuples():
        img = (f'<img src="{e(r.thumb)}" alt="" loading="lazy" referrerpolicy="no-referrer">'
               if isinstance(r.thumb, str) and r.thumb else "")
        views = f"조회 {int(r.views):,}" if not pd.isna(r.views) else ""
        label = "SHORTS" if r.kind == "쇼츠" else CH_ICON[r.channel]
        out.append(
            f'<a class="kh-tile" href="{e(r.url)}" target="_blank" rel="noopener">'
            f'<div class="th">{img}<span class="ch">{label}</span></div>'
            f'<div class="tx"><div class="tt">{highlight(r.title, q)}</div>'
            f'{f"<div class=sm>{highlight(r.summary[:160], q)}</div>" if r.summary else ""}'
            f'<div class="ft"><span>{r.date:%Y.%m.%d}</span><span>{views}</span></div></div></a>')
    return f'<div class="kh-grid">{"".join(out)}</div>'


def footer(meta: dict, counts: dict[str, int]) -> str:
    c = " · ".join(f"{k} {v:,}" for k, v in counts.items())
    return (f'<footer class="kh-foot"><div><b>출처</b> 한국에너지기술연구원 누리집 에너지움(보도자료·포토뉴스·기획기사), 유튜브 @KIER1977, 네이버 블로그 energium'
            f'<br><b>기사화</b> {e(meta.get("method", "-"))} · 수집 {e(meta.get("generated", "-"))}'
            f'<br><b>범위</b> 2023-01-01 이후 · {e(c)}</div>'
            f'<div>샘플 허브 — 정기 갱신 없음<br>조회수는 유튜브만 표시합니다(블로그는 비공개, 누리집은 자동 접속이 섞인 값)</div></footer>')
