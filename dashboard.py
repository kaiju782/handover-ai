"""계약 현황 대시보드 (예시 데이터).

공공기관 계약 현황 대시보드(빅스데이터 Tableau 구축 사례)를 참고해 만든 화면.
- 위: 예정가격 / 최초 계약 금액 / 최종 계약 금액 타일
- 왼쪽: 본부별 계약 현황 · 계약자별 계약 현황 Top N
- 오른쪽: 계약서 구분 · 계약 종류 · 계약 구분 도넛, 계약 방법 · 평균 계약 기간 막대
- 두 번째 탭: 계약 상세 목록

모든 수치는 화면 구성을 위한 가상 예시 데이터입니다.
"""
from __future__ import annotations

import random
from datetime import date

import pandas as pd
import streamlit as st

st.set_page_config(page_title="계약 현황 대시보드", layout="wide")

# ---------------------------------------------------------------------------
# 예시 데이터 만들기 (매번 같은 결과가 나오도록 고정 시드)
# ---------------------------------------------------------------------------
BONBU = ["수도운영본부", "수자원본부", "에너지본부", "경영본부", "건설본부"]
VENDORS = [
    "한빛정보통신(주)", "대운건설(주)", "청우엔지니어링", "미래테크(주)", "세종전기(주)",
    "우리시스템즈", "다산엔지니어링(주)", "하나환경(주)", "태백건설(주)", "한국계측기(주)",
    "보성산업(주)", "경일기계(주)", "나노솔루션", "모아테크(주)", "대성플랜트(주)",
    "유진테크(주)", "선진엔지니어링", "에이원시스템(주)",
]
SUBJECTS = {
    "공사": ["정수장 여과설비 개선", "노후관 교체", "배수지 보수", "댐 계측설비 설치", "솔라 수중설비 보강"],
    "용역": ["정보시스템 유지관리", "설계 용역", "안전점검 용역", "수질 분석 용역", "경영 컨설팅"],
    "물품": ["펌프 구매", "수질 계측기 구매", "전기설비 구매", "사무용 장비 구매", "배관 자재 구매"],
    "기타": ["보험 가입", "임차", "연료 구매", "폐기물 처리"],
}


def make_example_contracts(n: int = 150) -> pd.DataFrame:
    rnd = random.Random(20261221)
    rows = []
    for i in range(n):
        year = rnd.choices([2024, 2025, 2026], weights=[38, 52, 60])[0]
        month = rnd.randint(1, 12 if year < 2026 else 11)
        day = rnd.randint(1, 28)
        kind = rnd.choices(["공사", "용역", "물품", "기타"], weights=[30, 38, 22, 10])[0]
        method = rnd.choices(
            ["일반경쟁", "제한경쟁", "지명경쟁", "수의계약"],
            weights=[35, 30, 10, 25] if kind == "공사" else [30, 25, 5, 40],
        )[0]
        bonbu = rnd.choices(BONBU, weights=[30, 24, 18, 16, 12])[0]
        vendor = rnd.choice(VENDORS)
        sheet = rnd.choices(["총액계약", "단가계약"], weights=[65, 35])[0]
        구분 = rnd.choices(["신규", "변경", "계속"], weights=[70, 20, 10])[0]
        info = rnd.random() < 0.16
        expect = rnd.randint(30_000_000, 2_500_000_000) // 100_000 * 100_000
        first = int(expect * rnd.uniform(0.85, 0.995)) // 100_000 * 100_000
        if 구분 == "변경":
            final = int(first * rnd.uniform(1.05, 1.25)) // 100_000 * 100_000
        else:
            final = first
        days = {
            "공사": rnd.randint(150, 540),
            "용역": rnd.randint(90, 360),
            "물품": rnd.randint(30, 120),
            "기타": rnd.randint(30, 180),
        }[kind]
        subject = rnd.choice(SUBJECTS[kind])
        rows.append(
            {
                "계약번호": f"K{year}-{i + 1:03d}",
                "계약명": f"{year}년 {subject}",
                "체결일": date(year, month, day),
                "년도": year,
                "사업본부": bonbu,
                "계약자": vendor,
                "계약서 구분": sheet,
                "계약 종류": kind,
                "계약 구분": 구분,
                "계약 방법": method,
                "정보화 사업": "정보화" if info else "일반",
                "예정가격": expect,
                "최초 계약금액": first,
                "최종 계약금액": final,
                "계약기간(일)": days,
            }
        )
    df = pd.DataFrame(rows).sort_values("체결일").reset_index(drop=True)
    return df


if "contracts" not in st.session_state:
    st.session_state["contracts"] = make_example_contracts()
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

# ---------------------------------------------------------------------------
# 필터
# ---------------------------------------------------------------------------
c1, c2, c3, _ = st.columns([1.2, 1.2, 1.4, 2.2])
years = sorted(df["년도"].unique().tolist())
sel_year = c1.selectbox("계약 체결 연도", ["전체"] + [str(y) for y in years])
sel_info = c2.selectbox("정보화 사업", ["전체", "정보화", "일반"])
sel_bonbu = c3.selectbox("사업본부", ["전체"] + BONBU)

dff = df.copy()
if sel_year != "전체":
    dff = dff[dff["년도"] == int(sel_year)]
if sel_info != "전체":
    dff = dff[dff["정보화 사업"] == sel_info]
if sel_bonbu != "전체":
    dff = dff[dff["사업본부"] == sel_bonbu]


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


PALETTE = ["#2563eb", "#60a5fa", "#10b981", "#f59e0b", "#a78bfa", "#ef4444"]

# ---------------------------------------------------------------------------
# 머리글과 타일
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <div class="dash-header">
      <h2>📊 경영사무 계약 현황 대시보드</h2>
      <span>예시 데이터 · 케이워터 제안 데모 (실제 계약 자료 아님)</span>
    </div>
    """,
    unsafe_allow_html=True,
)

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
        <div class="sub">기초금액 합계</div></div>
      <div class="kpi"><div class="lab">최초 계약 금액</div><div class="val">{won(sum_first)}</div>
        <div class="sub">예정가격 대비 {((sum_first - sum_expect) / sum_expect * 100 if sum_expect else 0):+.1f}%</div></div>
      <div class="kpi dark"><div class="lab">최종 계약 금액</div><div class="val">{won(sum_final)}</div>
        <div class="sub">최초 계약금액 대비 <span class="{'up' if diff_pct >= 0 else 'down'}">{'▲' if diff_pct >= 0 else '▼'} {abs(diff_pct):.2f}%</span></div></div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab1, tab2 = st.tabs(["📈 계약 현황 요약", "📋 계약 상세 목록"])

with tab1:
    left, right = st.columns([1.25, 1.0])

    with left:
        by_bonbu = (
            dff.groupby("사업본부")["최종 계약금액"].sum().sort_values(ascending=False).items()
        )
        st.markdown(
            '<div class="panel"><h4>본부별 계약 현황</h4>'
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
    st.caption(f"{len(dff):,}건 · 최종 계약금액 큰 순")
    show = dff.sort_values("최종 계약금액", ascending=False).copy()
    show["예정가격(만원)"] = (show["예정가격"] / 1e4).round(0)
    show["최초 계약금액(만원)"] = (show["최초 계약금액"] / 1e4).round(0)
    show["최종 계약금액(만원)"] = (show["최종 계약금액"] / 1e4).round(0)
    cols = [
        "계약번호", "체결일", "계약명", "사업본부", "계약자", "계약서 구분", "계약 종류",
        "계약 구분", "계약 방법", "예정가격(만원)", "최초 계약금액(만원)", "최종 계약금액(만원)",
        "계약기간(일)", "정보화 사업",
    ]
    st.dataframe(show[cols], width="stretch", hide_index=True)

st.markdown(
    '<div class="note">※ 위 수치는 화면 구성을 위한 가상 예시 데이터입니다. 실제 계약 자료가 아닙니다.</div>',
    unsafe_allow_html=True,
)
