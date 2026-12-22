"""사내 업무 시스템 시연용 업무포털 — docs/kwater-erp/index.html을 Streamlit 화면에 내장해 보여 준다.

접속 URL: https://handover-ai-egtb9b3xsikqjcavpmyhvd.streamlit.app/krm_demo
(GitHub Pages API는 GitHub App 권한 부족으로 403 — docs/kwater-erp/ 파일은 Pages 활성화 시 그대로 사용 가능)
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="K-water 기술 | 사내 업무 시스템",
    page_icon=":material/water_drop:",
    layout="wide",
)

_html_path = Path(__file__).with_name("docs") / "kwater-erp" / "index.html"
_html = _html_path.read_text(encoding="utf-8")

st.markdown(
    """
    <style>
      .block-container { padding-top: 0.7rem; padding-bottom: 0.7rem; max-width: 100%; }
      .krm-bar { display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap;
                 background:#0F2942; color:#C9DAE8; border-radius:4px; padding:7px 12px; font-size:12px;
                 margin-bottom:8px; }
      .krm-bar b { color:#ffffff; }
      .krm-bar span.hint { color:#9FB8CE; font-size:11px; }
      /* 내장 iframe을 현재 창 높이에 맞춰 사내 업무 시스템 화면 내부가 스크롤되게 한다.
         (우측 하단 '업무 AI 도우미' 버튼이 Streamlit 내장 화면에서도 항상 보이도록) */
      div.stElementContainer:has(iframe[title="st.iframe"]) { height: calc(100vh - 112px) !important; flex: 0 0 auto !important; min-height: 520px; }
      iframe[title="st.iframe"] { height: 100% !important; }
    </style>
    <div class="krm-bar">
      <span><b>K-water 기술 | 사내 업무 시스템</b> 시연 화면 — 케이워터기술(주) 실제 내부 시스템이 아닌 시연용 UI입니다.</span>
      <span class="hint">Streamlit 내장 보기 · 전체 화면은 브라우저 F11</span>
    </div>
    """,
    unsafe_allow_html=True,
)

components.html(_html, height=1650, scrolling=True)
