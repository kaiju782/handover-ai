"""경영사무 인수인계 포털 — 입구(app.py).

st.navigation으로 두 화면을 묶는다.
  1) portal_home.py : 인수인계 포털 (메인) — 현황판 · 전체 채팅 · AI 도우미
  2) doc_tool.py    : 부가 기능 — 자료를 올리면 인수인계서 초안을 만드는 기존 도구
"""
from __future__ import annotations

import streamlit as st

portal = st.Page("portal_home.py", title="인수인계 포털", icon="🔄", default=True)
dash = st.Page("dashboard.py", title="계약 현황 대시보드", icon="📊")
doc_tool = st.Page("doc_tool.py", title="문서로 인수인계서 만들기", icon="📄")

st.navigation([portal, dash, doc_tool], position="sidebar", expanded=False).run()
