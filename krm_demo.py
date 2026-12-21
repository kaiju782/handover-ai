"""kRM 시연용 사내 업무포털 — docs/kwater-erp/index.html을 Streamlit 화면에 내장해 보여 준다.

GitHub Pages가 막혀 있을 때를 위한 대체 접속 경로:
  - 이 페이지: https://handover-ai-egtb9b3xsikqjcavpmyhvd.streamlit.app/krm_demo
  - 전체 화면(정적 서빙): https://handover-ai-egtb9b3xsikqjcavpmyhvd.streamlit.app/app/static/kwater-erp/index.html
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="K-water 기술 | 경영관리시스템(kRM)",
    page_icon="🏢",
    layout="wide",
)

_html_path = Path(__file__).with_name("docs") / "kwater-erp" / "index.html"
_html = _html_path.read_text(encoding="utf-8")

st.markdown(
    """
    <style>
      .block-container { padding-top: 0.7rem; padding-bottom: 0.7rem; max-width: 100%; }
      .krm-bar { display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap;
                 background:#071d38; color:#dbeafe; border-radius:8px; padding:8px 12px; font-size:12.5px;
                 margin-bottom:8px; }
      .krm-bar a { color:#7dd3fc; font-weight:700; text-decoration:none; }
      .krm-bar a:hover { text-decoration:underline; }
    </style>
    <div class="krm-bar">
      <span>🏢 <b>K-water 기술 | 경영관리시스템(kRM)</b> 시연 화면 — 케이워터기술(주) 실제 내부 시스템이 아닌 시연용 UI입니다.</span>
      <a href="/app/static/kwater-erp/index.html" target="_blank" rel="noopener">전체 화면으로 열기 ↗</a>
    </div>
    """,
    unsafe_allow_html=True,
)

components.html(_html, height=1650, scrolling=True)
