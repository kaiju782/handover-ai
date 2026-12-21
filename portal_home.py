"""경영사무 인수인계 포털 — 인계자 1·2·3과 인수자가 함께 쓰는 사이트.

첫 화면(메인)
  - 📋 인수인계 현황: 항목별 진행 상태·메모·질문
  - 💬 전체 채팅: 인계자 1·2·3과 인수자가 함께 보는 대화방
  - 🤖 AI 도우미: 현황 요약 · 질문 (지금은 Claude · Gemini · GPT API 키로 임시 운용)
부가 기능
  - doc_tool.py : 자료를 올리면 인수인계서 초안을 만드는 기존 도구(입구 app.py가 st.navigation으로 묶는다)

최종적으로는 AI 부분을 AWS Quick 기업 요금제로 옮긴다(portal_ai.py의 ask()만 교체).
"""
from __future__ import annotations

import html

import streamlit as st

import portal_ai as ai
import portal_db as db

db.init()

st.set_page_config(page_title="경영사무 인수인계 포털", page_icon="🔄", layout="wide")


# ---------------------------------------------------------------------------
# 화면 색 (라이트/다크 테마에 맞춰 고른다)
# ---------------------------------------------------------------------------

def _is_dark() -> bool:
    try:
        return str(st.context.theme.type).lower() == "dark"
    except Exception:
        return False


if _is_dark():
    _PAL = {
        "hero_bg": "rgba(96,165,250,.14)", "hero_bd": "rgba(96,165,250,.32)", "sub": "#9aa7bd",
        "todo_bg": "rgba(148,163,184,.18)", "todo_fg": "#cbd5e1", "todo_bd": "rgba(148,163,184,.40)",
        "doing_bg": "rgba(96,165,250,.20)", "doing_fg": "#93c5fd", "doing_bd": "rgba(96,165,250,.45)",
        "wait_bg": "rgba(251,191,36,.20)", "wait_fg": "#fcd34d", "wait_bd": "rgba(251,191,36,.45)",
        "done_bg": "rgba(52,211,153,.18)", "done_fg": "#6ee7b7", "done_bd": "rgba(52,211,153,.45)",
    }
else:
    _PAL = {
        "hero_bg": "rgba(37,99,235,.07)", "hero_bd": "rgba(37,99,235,.22)", "sub": "#5b6577",
        "todo_bg": "rgba(100,116,139,.13)", "todo_fg": "#475569", "todo_bd": "rgba(100,116,139,.32)",
        "doing_bg": "rgba(37,99,235,.11)", "doing_fg": "#1d4ed8", "doing_bd": "rgba(37,99,235,.30)",
        "wait_bg": "rgba(217,119,6,.13)", "wait_fg": "#b45309", "wait_bd": "rgba(217,119,6,.35)",
        "done_bg": "rgba(5,150,105,.12)", "done_fg": "#047857", "done_bd": "rgba(5,150,105,.32)",
    }

_CSS = """
<style>
  .block-container { padding-top: 1.3rem; max-width: 1060px; }
  .portal-hero { padding: 16px 20px; border-radius: 14px; background: %(hero_bg)s;
                 border: 1px solid %(hero_bd)s; margin-bottom: 6px; }
  .portal-title { font-size: 1.55rem; font-weight: 800; letter-spacing: -0.02em; }
  .portal-sub { margin-top: 3px; font-size: 0.93rem; color: %(sub)s; }
  .bl-badge { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 0.78rem;
              font-weight: 700; border: 1px solid transparent; white-space: nowrap; }
  .bl-todo  { background: %(todo_bg)s;  color: %(todo_fg)s;  border-color: %(todo_bd)s; }
  .bl-doing { background: %(doing_bg)s; color: %(doing_fg)s; border-color: %(doing_bd)s; }
  .bl-wait  { background: %(wait_bg)s;  color: %(wait_fg)s;  border-color: %(wait_bd)s; }
  .bl-done  { background: %(done_bg)s;  color: %(done_fg)s;  border-color: %(done_bd)s; }
  .item-title { font-size: 1.03rem; font-weight: 700; letter-spacing: -0.01em; margin-bottom: 1px; }
  .note-meta { font-size: 0.8rem; color: %(sub)s; }
</style>
""" % _PAL

st.markdown(_CSS, unsafe_allow_html=True)

_STATUS_CLASS = {
    "시작 전": "bl-todo",
    "작업 중": "bl-doing",
    "확인 대기": "bl-wait",
    "완료": "bl-done",
}

_HERO = (
    '<div class="portal-hero">'
    '<div class="portal-title">🔄 경영사무 인수인계 포털</div>'
    '<div class="portal-sub">케이워터기술(주) 경영지원본부 시연 · 인계자 1·2·3과 인수자가 한 곳에서 — 인수인계 현황 공유 · 질문 · 채팅</div>'
    '</div>'
)


def status_badge(status: str) -> str:
    return f'<span class="bl-badge {_STATUS_CLASS.get(status, "bl-todo")}">{html.escape(status)}</span>'


# ---------------------------------------------------------------------------
# 역할 고르기 (로그인 화면)
# ---------------------------------------------------------------------------

def render_login() -> None:
    st.markdown(_HERO, unsafe_allow_html=True)
    st.markdown("#### 누구로 들어오실래요?")
    st.caption("역할을 누르면 바로 들어갑니다. 이름은 남기고 싶을 때만 적어 주세요.")

    st.text_input("표시 이름 (선택)", key="login_name", placeholder="예: 양정모")

    cols = st.columns(2)
    for i, role in enumerate(db.ROLES):
        with cols[i % 2]:
            if st.button(f"{db.ROLE_ICON[role]} {role}", key=f"login_{role}", width="stretch"):
                st.session_state["role"] = role
                st.session_state["display_name"] = (st.session_state.get("login_name") or "").strip()
                st.rerun()

    st.divider()
    st.caption(
        "데모 버전이라 비밀번호 없이 역할만 고르면 들어옵니다. "
        "기업 도입 때는 사내 계정(SSO·IAM)과 AWS Quick 기업 요금제로 인증과 AI를 붙이는 구상이에요."
    )


if "role" not in st.session_state:
    render_login()
    st.stop()

ROLE: str = st.session_state["role"]
NAME: str = (st.session_state.get("display_name") or "").strip()


def me() -> str:
    return f"{ROLE} · {NAME}" if NAME else ROLE


# ---------------------------------------------------------------------------
# 사이드바 — 내 역할 / AI 설정(임시) / 최종 전환 / 부가 기능
# ---------------------------------------------------------------------------

def render_sidebar() -> tuple[str, str, str]:
    with st.sidebar:
        st.markdown("### 👤 지금 사용 중")
        st.markdown(f"**{db.ROLE_ICON.get(ROLE, '')} {me()}**")
        if st.button("🔄 역할 바꾸기", key="switch_role", width="stretch"):
            st.session_state.pop("role", None)
            st.session_state.pop("display_name", None)
            st.rerun()

        st.divider()
        st.markdown("### 🤖 AI 설정 (임시)")
        st.caption("Claude · Gemini · GPT 중 하나의 API 키를 넣으면 AI 기능이 움직여요.")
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
        st.markdown("**AWS Quick 기업 요금제**")
        st.caption("지금은 임시로 위 API 키로 돌리고, 최종적으로는 AWS Quick 기업 요금제로 결제해 이 시스템의 AI로 씁니다.")

        st.divider()
        st.page_link(
            "doc_tool.py",
            label="📄 문서로 인수인계서 만들기 (부가 기능)",
        )
        st.caption("기존 handover-ai 도구예요. 자료를 올리면 인수인계서 초안을 만들어 줍니다.")
    return provider, (api_key or "").strip(), (model or "").strip()


PROVIDER, API_KEY, MODEL = render_sidebar()


# ---------------------------------------------------------------------------
# 인수인계 현황판 탭
# ---------------------------------------------------------------------------

def render_item(it: dict, note_count: int) -> None:
    with st.container(border=True):
        head, tail = st.columns([5, 2])
        with head:
            st.markdown(f'<div class="item-title">{html.escape(it["title"])}</div>', unsafe_allow_html=True)
            st.caption(
                f"{db.ROLE_ICON.get(it['owner'], '')} 담당 {it['owner']} · "
                f"{it['updated_by']} 수정 · {it['updated_at']}"
            )
        with tail:
            st.markdown(
                f'<div style="text-align:right">{status_badge(it["status"])}</div>',
                unsafe_allow_html=True,
            )

        if it["detail"]:
            st.markdown(it["detail"])

        actions: list[tuple[str, str, str]] = []
        if ROLE in db.HANDOVER_ROLES:
            if it["status"] == "시작 전":
                actions.append(("▶ 작업 시작", "작업 중", "secondary"))
            if it["status"] in ("시작 전", "작업 중"):
                actions.append(("🙋 인수자 확인 요청", "확인 대기", "primary"))
            if it["status"] == "확인 대기":
                actions.append(("↩ 작업 중으로", "작업 중", "secondary"))
        else:
            if it["status"] in ("확인 대기", "작업 중"):
                actions.append(("✅ 확인 완료", "완료", "primary"))
            if it["status"] in ("완료", "확인 대기"):
                actions.append(("↩ 다시 작업 중", "작업 중", "secondary"))

        if actions:
            cols = st.columns(len(actions))
            for i, (label, target, kind) in enumerate(actions):
                with cols[i]:
                    if st.button(label, key=f"act_{it['id']}_{i}", type=kind, width="stretch"):
                        db.set_status(it["id"], target, me())
                        st.rerun()

        with st.expander(f"💬 메모·질문 ({note_count})" if note_count else "💬 메모·질문 남기기"):
            notes = db.list_notes(it["id"])
            if notes:
                for n in notes:
                    st.markdown(
                        f'<span class="note-meta">{html.escape(n["author"])} · {n["created_at"]}</span>',
                        unsafe_allow_html=True,
                    )
                    st.markdown(n["body"])
            else:
                st.caption("아직 메모가 없어요.")
            with st.form(f"note_form_{it['id']}", clear_on_submit=True):
                note_body = st.text_input(
                    "메모·질문", key=f"note_input_{it['id']}",
                    placeholder="질문이나 답변을 남겨 주세요", label_visibility="collapsed",
                )
                note_sent = st.form_submit_button("남기기")
            if note_sent:
                if note_body.strip():
                    db.add_note(it["id"], me(), note_body.strip())
                    st.rerun()
                else:
                    st.caption("내용을 적어 주세요.")

        with st.expander("✏️ 항목 고치기·삭제"):
            with st.form(f"edit_form_{it['id']}"):
                e_title = st.text_input("제목", value=it["title"], key=f"edit_title_{it['id']}")
                e_detail = st.text_area("내용", value=it["detail"], key=f"edit_detail_{it['id']}", height=80)
                owner_idx = db.HANDOVER_ROLES.index(it["owner"]) if it["owner"] in db.HANDOVER_ROLES else 0
                e_owner = st.selectbox(
                    "담당 인계자", db.HANDOVER_ROLES, index=owner_idx, key=f"edit_owner_{it['id']}"
                )
                saved = st.form_submit_button("저장")
            if saved:
                if e_title.strip():
                    db.edit_item(it["id"], e_title.strip(), e_detail.strip(), e_owner, me())
                    st.rerun()
                else:
                    st.caption("제목은 비울 수 없어요.")
            if st.button("🗑️ 이 항목 삭제", key=f"del_{it['id']}"):
                db.delete_item(it["id"])
                st.rerun()
            st.caption("삭제하면 이 항목의 메모도 함께 사라져요.")


def render_board() -> None:
    all_items = db.list_items()
    total = len(all_items)
    by_status = {s: sum(1 for it in all_items if it["status"] == s) for s in db.STATUSES}
    done = by_status["완료"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("전체 항목", f"{total}개")
    c2.metric("작업 중", f"{by_status['작업 중']}개")
    c3.metric("확인 대기", f"{by_status['확인 대기']}개")
    c4.metric("완료", f"{done}개")
    if total:
        st.progress(done / total, text=f"완료 {done}/{total}")

    f1, f2 = st.columns(2)
    with f1:
        owner_filter = st.selectbox("담당 인계자", ["전체"] + db.HANDOVER_ROLES, key="filter_owner")
    with f2:
        status_filter = st.selectbox("상태", ["전체"] + db.STATUSES, key="filter_status")

    with st.expander("➕ 새 인수인계 항목 올리기", expanded=(total == 0)):
        with st.form("add_item_form", clear_on_submit=True):
            n_title = st.text_input("항목 제목", placeholder="예: '27년 본사 사옥 시설관리(청소) 용역 계약 인계")
            n_detail = st.text_area(
                "내용 — 인수자가 알아야 할 절차·파일 위치·담당자를 적어 주세요", height=90
            )
            default_owner = ROLE if ROLE in db.HANDOVER_ROLES else db.HANDOVER_ROLES[0]
            n_owner = st.selectbox(
                "담당 인계자", db.HANDOVER_ROLES,
                index=db.HANDOVER_ROLES.index(default_owner), key="new_owner",
            )
            added = st.form_submit_button("현황판에 올리기", type="primary")
        if added:
            if n_title.strip():
                db.add_item(n_title.strip(), n_detail.strip(), n_owner, me())
                st.rerun()
            else:
                st.warning("제목은 꼭 적어 주세요.")

    items = [
        it for it in all_items
        if (owner_filter == "전체" or it["owner"] == owner_filter)
        and (status_filter == "전체" or it["status"] == status_filter)
    ]
    if not items:
        st.caption("조건에 맞는 항목이 없어요.")
    counts = db.note_counts()
    for it in items:
        render_item(it, counts.get(it["id"], 0))

    st.caption("처음 들어 있을 때 보이는 5개 항목은 케이워터기술(주) 경영지원본부 공개 계약 기록 기반 예시예요. 고치거나 지우고 우리 팀 항목으로 채워 주세요.")


# ---------------------------------------------------------------------------
# 전체 채팅 탭
# ---------------------------------------------------------------------------

@st.fragment(run_every="4s", key="chat_stream")
def _chat_stream() -> None:
    msgs = db.list_messages(200)
    with st.container(height=440, border=True):
        if not msgs:
            st.caption("아직 메시지가 없어요. 첫 마디를 남겨 보세요.")
        for m in msgs:
            is_ai = m["kind"] == "ai"
            if is_ai:
                avatar = db.ROLE_ICON["AI 도우미"]
            else:
                avatar = db.ROLE_ICON.get(m["author"].split(" · ")[0], "💬")
            with st.chat_message(m["author"], avatar=avatar):
                st.markdown(m["body"])
                st.caption(m["created_at"])


def render_chat() -> None:
    st.caption("인계자 1·2·3과 인수자가 모두 보는 대화방이에요. 새 메시지는 몇 초 안에 저절로 나타납니다.")
    _chat_stream()
    with st.form("chat_form", clear_on_submit=True):
        c1, c2 = st.columns([5, 1])
        with c1:
            msg = st.text_input(
                "메시지", key="chat_msg",
                placeholder="메시지를 쓰고 Enter — 모두에게 보여요", label_visibility="collapsed",
            )
        with c2:
            sent = st.form_submit_button("보내기", width="stretch")
    if sent and msg.strip():
        db.add_message(me(), msg.strip())
        st.rerun()
    st.caption("AI에게 현황을 요약시켜 채팅에 남기려면 🤖 AI 도우미 탭에서 '지금 현황 한눈에 요약'을 눌러 주세요.")


# ---------------------------------------------------------------------------
# AI 도우미 탭
# ---------------------------------------------------------------------------

AI_SYSTEM = (
    "당신은 경영사무 인수인계를 돕는 AI 도우미입니다. "
    "반드시 아래 [인수인계 현황판]과 [최근 채팅]에 적힌 내용만 근거로 한국어로 짧고 분명하게 답하세요. "
    "적혀 있지 않은 내용은 지어내지 말고 '현황판에는 없습니다'라고 말하세요."
)


def render_ai() -> None:
    st.markdown("#### 🤖 AI 도우미")
    st.caption(
        "지금은 Claude · Gemini · GPT 중 고른 제공자의 API 키로 답합니다. "
        "최종적으로는 AWS Quick 기업 요금제에서 이 기능이 돌아가도록 바꿉니다."
    )

    ready = bool(API_KEY)
    if not ready:
        st.info(
            "왼쪽 사이드바 **🤖 AI 설정 (임시)** 에 API 키를 넣으면 바로 쓸 수 있어요. "
            "키는 이 브라우저 세션에만 머물고 서버에는 저장되지 않습니다."
        )

    c1, c2 = st.columns(2)
    with c1:
        ask_summary = st.button("📝 지금 현황 한눈에 요약", type="primary", width="stretch", disabled=not ready)
    with c2:
        ask_questions = st.button("❓ 인수자가 꼭 확인할 질문 3개", width="stretch", disabled=not ready)

    with st.form("ai_q_form", clear_on_submit=True):
        question = st.text_input(
            "AI에게 물어보기", key="ai_question",
            placeholder="예: 아직 확인 안 된 항목만 정리해 줘", label_visibility="collapsed",
        )
        ask_button = st.form_submit_button("질문하기", disabled=not ready)

    if ask_summary or ask_questions or ask_button:
        if not ready:
            st.warning("먼저 왼쪽 사이드바에서 API 키를 넣어 주세요.")
        elif ask_button and not question.strip():
            st.warning("질문을 적어 주세요.")
        else:
            context = db.board_text()
            if ask_summary:
                title = "📝 현황 요약"
                prompt = (
                    "아래 인수인계 현황판과 최근 채팅을 보고, 지금 인수인계가 어디까지 진행됐는지 3~5줄로 요약해 주세요. "
                    "이어서 아직 남은 확인 사항을 3개 이내의 불릿으로 적어 주세요.\n\n" + context
                )
            elif ask_questions:
                title = "❓ 인수자가 꼭 확인할 질문 3개"
                prompt = (
                    "아래 인수인계 현황판에서 아직 비어 있거나 부족해 보이는 부분을 근거로, "
                    "인수자가 인계자에게 꼭 물어봐야 할 질문 3개를 번호를 붙여 적어 주세요. "
                    "각 질문 아래에 왜 그 질문이 필요한지 한 줄로 덧붙여 주세요.\n\n" + context
                )
            else:
                title = f"💬 {question.strip()[:60]}"
                prompt = context + "\n\n[질문]\n" + question.strip()

            with st.spinner("AI가 현황판을 읽는 중…"):
                try:
                    reply = ai.ask(PROVIDER, API_KEY, MODEL, AI_SYSTEM, prompt)
                except ai.AIError as exc:
                    st.error(str(exc))
                    reply = ""
            if reply:
                st.session_state["ai_result"] = {
                    "title": title, "body": reply, "model": f"{PROVIDER} · {MODEL}",
                }
                if ask_summary:
                    db.add_message("AI 도우미", reply, kind="ai")

    result = st.session_state.get("ai_result")
    if result:
        with st.container(border=True):
            st.markdown(f"**{result['title']}**")
            st.markdown(result["body"])
            st.caption(result["model"])


# ---------------------------------------------------------------------------
# 본문
# ---------------------------------------------------------------------------

st.markdown(_HERO, unsafe_allow_html=True)

tab_board, tab_chat, tab_ai = st.tabs(["📋 인수인계 현황", "💬 전체 채팅", "🤖 AI 도우미"])
with tab_board:
    render_board()
with tab_chat:
    render_chat()
with tab_ai:
    render_ai()

st.divider()
st.page_link(
    "doc_tool.py",
    label="📄 부가 기능 · 자료를 올리면 AI가 인수인계서 초안을 만드는 도구 (기존 handover-ai)",
)
st.caption("데모 사이트예요. 앱 서버가 잠들었다 깨어나면 저장한 내용이 처음 예시 상태로 돌아갈 수 있어요.")
