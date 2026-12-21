"""계약 현황 대시보드 — 케이워터기술(주) 나라장터 공개 계약 기록 19건 (2024~2026).

공공기관 계약 현황 대시보드(빅스데이터 Tableau 구축 사례)를 참고해 만든 화면.
- 위: 계약 건수 · 예정가격 · 최초 계약 금액 · 최종 계약 금액 타일
- 왼쪽: 소관 본부별 계약 현황 · 계약자별 계약 현황 Top N
- 오른쪽: 계약서 구분 · 계약 종류 · 계약 구분 도넛, 계약 방법 · 평균 계약 기간 막대
- 두 번째 탭: 계약 상세 목록
- 세 번째 탭: AI 에이전트 (요약 · 다시 확인할 계약 · 질문 3개 · 자유 질문)

데이터 출처: 나라장터 공개 계약 기록 기반 (2024~2026, 케이워터기술 주식회사) · 일부 부서/예정가격은 시연용 보완
- 계약명·계약번호·공고번호·계약상대자·계약방법·계약금액·계약기간: 공개 계약 기록 원문
- 예정가격: 공개 공고·개찰 자료 또는 공식 낙찰률 역산(수차발전기 영상 1건만 시연용 보완)
- 소관 본부·계약 구분·정보화 사업 구분: 계약명 기준 시연용 분류
- '27년 본사 사옥 시설관리(청소) 용역은 원 기록에 체결일이 없어 등록일(2026-12-18)을 체결일로 표기
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

import portal_ai as ai
from kwater_contracts import CONTRACTS, SUMMARY

st.set_page_config(page_title="계약 현황 대시보드", layout="wide")

# ---------------------------------------------------------------------------
# 케이워터기술(주) 공개 계약 기록 19건 → 화면용 표
# ---------------------------------------------------------------------------
SOURCE_BADGE = "나라장터 공개 계약 기록 기반 (2024~2026, 케이워터기술 주식회사) · 일부 부서/예정가격은 시연용 보완"
BONBU = ["경영지원본부", "인프라개선본부"]


def make_kwater_contracts() -> pd.DataFrame:
    """나라장터 공개 계약 기록 19건을 대시보드 열 이름에 맞춰 돌려준다."""
    rows = []
    for c in CONTRACTS:
        rows.append(
            {
                "계약번호": c["계약번호"],
                "공고번호": c["공고번호"] or "-",
                "계약명": c["계약명"],
                "체결일": c["체결일"],
                "년도": c["년도"],
                "소관 본부": c["소관본부"],
                "계약자": c["계약상대자"],
                "계약서 구분": c["계약서구분"],
                "계약 종류": c["계약종류"],
                "계약 구분": c["계약구분"],
                "계약 방법": c["계약방법"],
                "정보화 사업": c["정보화사업"],
                "예정가격": c["예정가격"],
                "예정가격 근거": c["예정가격근거"],
                "최초 계약금액": c["계약금액"],
                "최종 계약금액": c["계약금액"],
                "계약기간(일)": c["계약기간"],
                "사업계열": c["사업계열"],
                "비고": c["비고"],
            }
        )
    return pd.DataFrame(rows).sort_values(["체결일", "계약번호"]).reset_index(drop=True)


if "contracts" not in st.session_state:
    st.session_state["contracts"] = make_kwater_contracts()
df = st.session_state["contracts"]

# ---------------------------------------------------------------------------
# 스타일
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .dash-header {background:#123a6b; color:#fff; padding:14px 22px; border-radius:10px 10px 0 0;
                  display:flex; justify-content:space-between; align-items:center;}
    .dash-header h2 {margin:0; font-size:22px; color:#fff;}
    .dash-header span {font-size:13px; opacity:.85;}
    .src-badge {background:#f1f5f9; border:1px solid #d8dee8; border-top:none; border-radius:0 0 10px 10px;
                padding:7px 22px; font-size:12.5px; color:#475569; margin-bottom:10px;}
    .kpi-row {display:flex; gap:14px; margin:14px 0 4px;}
    .kpi {flex:1; border:1px solid #d8dee8; border-radius:10px; padding:14px 16px; background:#fff;}
    .kpi.dark {background:#123a6b; color:#fff; border-color:#123a6b;}
    .kpi .lab {font-size:14px; font-weight:600; color:#334155;}
    .kpi.dark .lab {color:#dbe6f7;}
    .kpi .val {font-size:24px; font-weight:800; margin-top:8px; color:#0f172a;}
    .kpi.dark .val {color:#fff;}
    .kpi .sub {font-size:12px; margin-top:4px; color:#475569;}
    .kpi.dark .sub {color:#cfe0ff;}
    .up {color:#c0392b; font-weight:700;}
    .down {color:#2e7d32; font-weight:700;}
    .panel {border:1px solid #d8dee8; border-radius:10px; padding:12px 16px 14px; background:#fff; margin-bottom:12px;}
    .panel h4 {margin:0 0 10px; font-size:15px; color:#0f172a;}
    .bar-row {display:flex; align-items:center; gap:8px; margin:5px 0; font-size:13px;}
    .bar-name {width:120px; text-align:right; color:#334155; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
    .bar-track {flex:1; background:#eef2f7; border-radius:4px; height:16px; position:relative;}
    .bar-fill {background:#2563eb; height:16px; border-radius:4px;}
    .bar-val {width:74px; color:#475569; font-variant-numeric:tabular-nums;}
    .legend {display:flex; flex-wrap:wrap; gap:4px 12px; font-size:12px; color:#475569; margin-top:4px;}
    .legend i {display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:4px;}
    .donut-wrap {text-align:center;}
    .note {font-size:12px; color:#64748b; margin-top:2px;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <div class="dash-header">
      <h2>📊 경영사무 계약 현황 대시보드</h2>
      <span>케이워터기술(주) · 2024~2026 공개 계약 {len(df)}건</span>
    </div>
    <div class="src-badge">📎 출처: {SOURCE_BADGE}</div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# 필터
# ---------------------------------------------------------------------------
c1, c2, c3, _ = st.columns([1.2, 1.2, 1.4, 2.2])
years = sorted(df["년도"].unique().tolist())
sel_year = c1.selectbox("계약 체결 연도", ["전체"] + [str(y) for y in years])
sel_info = c2.selectbox("정보화 사업", ["전체", "정보화", "일반"])
sel_bonbu = c3.selectbox("소관 본부", ["전체"] + BONBU)

dff = df.copy()
if sel_year != "전체":
    dff = dff[dff["년도"] == int(sel_year)]
if sel_info != "전체":
    dff = dff[dff["정보화 사업"] == sel_info]
if sel_bonbu != "전체":
    dff = dff[dff["소관 본부"] == sel_bonbu]


def won(v: float) -> str:
    if v >= 1e8:
        return f"{v / 1e8:,.1f}억원"
    return f"{v / 1e4:,.0f}만원"


def donut_svg(items: list[tuple[str, float]], colors: list[str], size: int = 150) -> str:
    total = sum(v for _, v in items) or 1
    r = 40
    c = 2 * 3.141592653589793 * r
    seg = []
    offset = 0.0
    for (name, v), col in zip(items, colors):
        ln = v / total * c
        seg.append(
            f'<circle r="{r}" cx="60" cy="60" fill="none" stroke="{col}" stroke-width="22" '
            f'stroke-dasharray="{ln:.2f} {c - ln:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 60 60)"><title>{name} {v:.0f}건</title></circle>'
        )
        offset += ln
    legend = "".join(
        f'<span><i style="background:{col}"></i>{name} {v / total * 100:.0f}%</span>'
        for (name, v), col in zip(items, colors)
    )
    joined = "".join(seg)
    return (
        f'<div class="donut-wrap"><svg width="{size}" height="{size}" viewBox="0 0 120 120">{joined}</svg>'
        f'<div class="legend" style="justify-content:center">{legend}</div></div>'
    )


def bars_html(pairs: list[tuple[str, float]], unit: str = "억원", name_w: int = 120) -> str:
    if not pairs:
        return "<div class='note'>표시할 항목이 없습니다.</div>"
    mx = max(v for _, v in pairs) or 1
    out = []
    for name, v in pairs:
        w = v / mx * 100
        label = f"{v / 1e8:,.1f}{unit}" if unit == "억원" else f"{v:,.0f}{unit}"
        out.append(
            f'<div class="bar-row"><div class="bar-name" style="width:{name_w}px">{name}</div>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{w:.1f}%"></div></div>'
            f'<div class="bar-val">{label}</div></div>'
        )
    return "".join(out)




# ---------------------------------------------------------------------------
# 사이드바 — AI 설정 (임시, 포털과 같은 키를 쓴다)
# ---------------------------------------------------------------------------

def render_ai_sidebar() -> tuple[str, str, str]:
    with st.sidebar:
        st.divider()
        st.markdown("### 🤖 AI 설정 (임시)")
        st.caption("Claude · Gemini · GPT 중 하나의 API 키를 넣으면 AI 에이전트가 움직여요.")
        provider = st.selectbox("제공자", list(ai.PROVIDERS), key="ai_provider")
        info = ai.PROVIDERS[provider]
        api_key = st.text_input(
            f"{provider} API 키", type="password", key=f"ai_key_{provider}",
            placeholder="API 키를 붙여넣기",
        )
        model = st.text_input("모델", value=info["default_model"], key=f"ai_model_{provider}")
        if (api_key or "").strip():
            st.caption(f"✅ {provider} 키 입력됨 — 이 브라우저 세션에만 머물고 서버에는 저장되지 않아요.")
        else:
            st.caption("키는 이 브라우저 세션에만 머물고 서버에는 저장되지 않아요.")
        st.caption(f"키 발급: {info['key_url']}")
        st.divider()
        st.markdown("### 🏢 최종 전환")
        st.caption("지금은 임시로 위 API 키로 돌리고, 최종적으로는 AWS Quick 기업 요금제로 이 AI 에이전트를 씁니다.")
    return provider, (api_key or "").strip(), (model or "").strip()


PROVIDER, API_KEY, MODEL = render_ai_sidebar()

AI_SYSTEM = (
    "너는 공공기관 계약 현황 대시보드의 AI 에이전트다. "
    "아래에 주어지는 계약 집계 자료만 근거로 한국어로 짧고 분명하게 답한다. "
    "자료에 없는 수치나 기관 이름은 지어내지 말고, 확인할 수 없다고 말한다. "
    "금액은 억원/만원 단위로 읽기 쉽게 쓰고, 답은 3~6줄 또는 불릿 3~5개로 정리한다."
)


def build_contract_context(frame: pd.DataFrame) -> str:
    """지금 필터에 걸린 계약만으로 AI에게 넘길 요약 글을 만든다."""
    n = len(frame)
    se, sf, so = frame["예정가격"].sum(), frame["최초 계약금액"].sum(), frame["최종 계약금액"].sum()
    L = [
        f"[조회 조건] 연도={sel_year}, 정보화 사업={sel_info}, 소관 본부={sel_bonbu} ({n}건, 케이워터기술(주) 나라장터 공개 계약 기록 기반)",
        f"[총괄] 예정가격 {won(se)}, 최초 계약금액 {won(sf)}, 최종 계약금액 {won(so)}, "
        f"최초 대비 {(so - sf) / sf * 100 if sf else 0:+.2f}%, 예정가격 대비 체결률 {sf / se * 100 if se else 0:.1f}%",
        "",
        "[소관 본부별 최종 계약금액]",
    ]
    for k, v in frame.groupby("소관 본부")["최종 계약금액"].agg(["sum", "count"]).sort_values("sum", ascending=False).iterrows():
        L.append(f"- {k}: {won(v['sum'])} ({int(v['count'])}건)")

    for col in ("계약 종류", "계약 방법", "계약 구분", "계약서 구분"):
        vc = frame[col].value_counts()
        L.append(f"[{col}] " + ", ".join(f"{k} {v}건({v / n * 100:.0f}%)" for k, v in vc.items()))

    L.append("")
    L.append("[계약자별 최종 계약금액 상위 10]")
    topv = frame.groupby("계약자")["최종 계약금액"].agg(["sum", "count"]).sort_values("sum", ascending=False).head(10)
    for k, v in topv.iterrows():
        L.append(f"- {k}: {won(v['sum'])} ({int(v['count'])}건)")

    L.append("")
    L.append("[연도별 갱신 사업 금액 변화 (같은 사업 계열, 체결일 순)]")
    series = frame[frame["사업계열"].astype(str).str.len() > 0].sort_values("체결일")
    if series.empty:
        L.append("- 없음")
    prev: dict[str, float] = {}
    for _, r in series.iterrows():
        key = r["사업계열"]
        amount = float(r["최종 계약금액"])
        line = f"- {key} / {r['년도']}년 {r['계약명']} / {r['계약자']} / {won(amount)}"
        if key in prev and prev[key]:
            line += f" (전년 대비 {(amount - prev[key]) / prev[key] * 100:+.1f}%)"
        L.append(line)
        prev[key] = amount

    L.append("")
    L.append("[예정가격 대비 체결률이 낮은 계약 상위 5]")
    low = frame.assign(체결률=frame["최종 계약금액"] / frame["예정가격"] * 100).sort_values("체결률").head(5)
    for _, r in low.iterrows():
        L.append(
            f"- {r['계약번호']} {r['계약명']} / {r['계약자']} / {r['계약 방법']} / "
            f"체결률 {r['체결률']:.1f}% ({won(r['예정가격'])} 대비 {won(r['최종 계약금액'])}, 근거: {r['예정가격 근거']})"
        )

    L.append("")
    L.append("[최종 계약금액 상위 10 계약]")
    for _, r in frame.sort_values("최종 계약금액", ascending=False).head(10).iterrows():
        L.append(
            f"- {r['계약번호']} {r['계약명']} / {r['소관 본부']} / {r['계약자']} / {r['계약 종류']} / "
            f"{r['계약 방법']} / {won(r['최종 계약금액'])} / 기간 {int(r['계약기간(일)'])}일 / {r['체결일']}"
        )
    return "\n".join(L)

PALETTE = ["#2563eb", "#60a5fa", "#10b981", "#f59e0b", "#a78bfa", "#ef4444"]

# ---------------------------------------------------------------------------
# 머리글과 타일
# ---------------------------------------------------------------------------
if dff.empty:
    st.info("선택한 조건에 해당하는 계약이 없습니다.")
    st.stop()

sum_expect = dff["예정가격"].sum()
sum_first = dff["최초 계약금액"].sum()
sum_final = dff["최종 계약금액"].sum()
diff_pct = (sum_final - sum_first) / sum_first * 100 if sum_first else 0

st.markdown(
    f"""
    <div class="kpi-row">
      <div class="kpi"><div class="lab">계약 건수</div><div class="val">{len(dff):,}건</div>
        <div class="sub">예정가격 대비 체결률 {(sum_first / sum_expect * 100 if sum_expect else 0):.1f}%</div></div>
      <div class="kpi"><div class="lab">예정가격</div><div class="val">{won(sum_expect)}</div>
        <div class="sub">공개 공고 기준 합계 (일부 낙찰률 역산)</div></div>
      <div class="kpi"><div class="lab">최초 계약 금액</div><div class="val">{won(sum_first)}</div>
        <div class="sub">예정가격 대비 {((sum_first - sum_expect) / sum_expect * 100 if sum_expect else 0):+.1f}%</div></div>
      <div class="kpi dark"><div class="lab">최종 계약 금액</div><div class="val">{won(sum_final)}</div>
        <div class="sub">최초 계약금액 대비 <span class="{'up' if diff_pct >= 0 else 'down'}">{'▲' if diff_pct >= 0 else '▼'} {abs(diff_pct):.2f}%</span></div></div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab1, tab2, tab3 = st.tabs(["📈 계약 현황 요약", "📋 계약 상세 목록", "🤖 AI 에이전트"])

with tab1:
    left, right = st.columns([1.25, 1.0])

    with left:
        by_bonbu = (
            dff.groupby("소관 본부")["최종 계약금액"].sum().sort_values(ascending=False).items()
        )
        st.markdown(
            '<div class="panel"><h4>소관 본부별 계약 현황</h4>'
            + bars_html([(k, v) for k, v in by_bonbu])
            + "</div>",
            unsafe_allow_html=True,
        )

        top_n = st.slider("계약자별 Top N", 5, 15, 10)
        by_vendor = (
            dff.groupby("계약자")["최종 계약금액"].sum().sort_values(ascending=False).head(top_n)
        )
        st.markdown(
            f'<div class="panel"><h4>계약자별 계약 현황 (Top {top_n})</h4>'
            + bars_html(list(by_vendor.items()), name_w=140)
            + "</div>",
            unsafe_allow_html=True,
        )

    with right:
        col_a, col_b = st.columns(2)
        with col_a:
            d1 = dff["계약서 구분"].value_counts()
            st.markdown(
                '<div class="panel"><h4>계약서 구분</h4>'
                + donut_svg(list(d1.items()), PALETTE)
                + "</div>",
                unsafe_allow_html=True,
            )
            d3 = dff["계약 구분"].value_counts()
            st.markdown(
                '<div class="panel"><h4>계약 구분</h4>'
                + donut_svg(list(d3.items()), PALETTE[1:])
                + "</div>",
                unsafe_allow_html=True,
            )
        with col_b:
            d2 = dff["계약 종류"].value_counts()
            st.markdown(
                '<div class="panel"><h4>계약 종류</h4>'
                + donut_svg(list(d2.items()), PALETTE[: len(d2)])
                + "</div>",
                unsafe_allow_html=True,
            )
            d4 = dff["계약 방법"].value_counts()
            st.markdown(
                '<div class="panel"><h4>계약 방법</h4>'
                + bars_html([(k, float(v)) for k, v in d4.items()], unit="건", name_w=80)
                + "</div>",
                unsafe_allow_html=True,
            )

        avg_days = dff.groupby("계약 종류")["계약기간(일)"].mean().round(0).sort_values(ascending=False)
        st.markdown(
            '<div class="panel"><h4>평균 계약 기간 (계약 종류별)</h4>'
            + bars_html([(k, float(v)) for k, v in avg_days.items()], unit="일", name_w=80)
            + "</div>",
            unsafe_allow_html=True,
        )

with tab2:
    st.caption(f"{len(dff):,}건 · 최종 계약금액 큰 순 · {SOURCE_BADGE}")
    show = dff.sort_values("최종 계약금액", ascending=False).copy()
    show["예정가격(만원)"] = (show["예정가격"] / 1e4).round(0)
    show["최초 계약금액(만원)"] = (show["최초 계약금액"] / 1e4).round(0)
    show["최종 계약금액(만원)"] = (show["최종 계약금액"] / 1e4).round(0)
    cols = [
        "계약번호", "공고번호", "체결일", "계약명", "소관 본부", "계약자", "계약서 구분", "계약 종류",
        "계약 구분", "계약 방법", "예정가격(만원)", "예정가격 근거", "최초 계약금액(만원)", "최종 계약금액(만원)",
        "계약기간(일)", "정보화 사업",
    ]
    st.dataframe(show[cols], width="stretch", hide_index=True)


with tab3:
    ready = bool(API_KEY and MODEL)
    st.caption(
        f"지금 필터 기준(연도 {sel_year} · 정보화 {sel_info} · 소관 본부 {sel_bonbu})의 계약 자료만 읽어서 답해요. "
        "나라장터 공개 계약 기록(2024~2026) 기준이며 일부 부서/예정가격은 시연용 보완값입니다."
    )
    if not ready:
        st.info("왼쪽 사이드바 **🤖 AI 설정 (임시)** 에 API 키를 넣으면 AI 에이전트가 바로 움직여요.")

    c1, c2, c3 = st.columns(3)
    ask_summary = c1.button("📝 계약 현황 요약", type="primary", width="stretch", disabled=not ready)
    ask_risk = c2.button("🔎 다시 확인할 계약 찾기", width="stretch", disabled=not ready)
    ask_q3 = c3.button("❓ 담당자가 더 확인할 질문 3개", width="stretch", disabled=not ready)

    with st.form("dash_ai_form", clear_on_submit=True):
        question = st.text_input(
            "AI에게 물어보기", key="dash_ai_question",
            placeholder="예: 수의계약 비중이 큰 본부는 어디야? / 임차료가 많이 오른 계약만 보여 줘",
            label_visibility="collapsed",
        )
        ask_button = st.form_submit_button("질문하기", disabled=not ready)

    if ask_summary or ask_risk or ask_q3 or ask_button:
        if ask_button and not question.strip():
            st.warning("질문을 적어 주세요.")
        else:
            context = build_contract_context(dff)
            if ask_summary:
                title = "📝 계약 현황 요약"
                prompt = (
                    "아래 계약 현황 자료를 보고 ① 총괄 현황 ② 소관 본부별 특징 ③ 눈에 띄는 점(상위 계약자·연도별 갱신 계약 금액 변화·체결률 등)을 "
                    "3~5개의 짧은 불릿으로 요약해 주세요. 숫자는 자료에 있는 값만 쓰세요.\n\n" + context
                )
            elif ask_risk:
                title = "🔎 다시 확인할 계약"
                prompt = (
                    "아래 계약 현황 자료에서 담당자가 다시 확인해 볼 만한 계약을 3~5개 골라 주세요. "
                    "연도별 갱신 계약의 금액 상승(청소 용역·단체보험·클라우드 임차료), 특정 계약자 쏠림, "
                    "예정가격 대비 체결률이 낮은 건, 수의계약 비중 등을 근거로 쓰고, "
                    "각각 왜 눈여겨봐야 하는지 한 줄씩 덧붙여 주세요.\n\n" + context
                )
            elif ask_q3:
                title = "❓ 담당자가 더 확인할 질문 3개"
                prompt = (
                    "이 계약 현황 자료를 받은 담당자가 추가로 확인해 보면 좋을 질문 3개를 번호를 붙여 적고, "
                    "각 질문이 왜 필요한지 한 줄로 덧붙여 주세요.\n\n" + context
                )
            else:
                title = f"💬 {question.strip()[:60]}"
                prompt = context + "\n\n[질문]\n" + question.strip()

            with st.spinner("AI 에이전트가 계약 자료를 읽는 중…"):
                try:
                    reply = ai.ask(PROVIDER, API_KEY, MODEL, AI_SYSTEM, prompt)
                except ai.AIError as exc:
                    st.error(str(exc))
                    reply = ""
            if reply:
                st.session_state["dash_ai_result"] = {
                    "title": title, "body": reply, "model": f"{PROVIDER} · {MODEL}",
                }

    result = st.session_state.get("dash_ai_result")
    if result:
        with st.container(border=True):
            st.markdown(f"**{result['title']}**")
            st.markdown(result["body"])
            st.caption(result["model"])

st.markdown(
    '<div class="note">※ 출처: 나라장터 공개 계약 기록 기반 (2024~2026, 케이워터기술 주식회사 19건 · 합계 43억 4,337만원; 2024.1.1.~2026.12.20. 등록분). '
    '예정가격은 공개 공고·개찰 자료 또는 공식 낙찰률 역산값이며 수차발전기 분해점검 교육용 영상 1건만 시연용 보완값입니다. '
    '소관 본부·계약 구분·정보화 사업 구분은 계약명 기준 시연용 분류입니다. '
    '최초·최종 계약금액은 공개 계약 기록의 계약금액을 그대로 사용했습니다. '
    "'27년 본사 사옥 시설관리(청소) 용역은 원 기록에 체결일이 없어 등록일(2026-12-18)을 체결일로 표기했습니다.</div>",
    unsafe_allow_html=True,
)
