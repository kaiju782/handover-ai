"""인수인계 포털 저장소 — SQLite 한 파일(portal.db).

역할: 인계자 1·2·3 / 인수자
저장하는 것: 인수인계 현황 항목(items), 항목별 메모·질문(notes), 전체 채팅(messages)
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
DB_PATH = Path(__file__).with_name("portal.db")

ROLES = ["인계자 1", "인계자 2", "인계자 3", "인수자"]
HANDOVER_ROLES = ["인계자 1", "인계자 2", "인계자 3"]
STATUSES = ["시작 전", "작업 중", "확인 대기", "완료"]

ROLE_ICON = {
    "인계자 1": "1️⃣",
    "인계자 2": "2️⃣",
    "인계자 3": "3️⃣",
    "인수자": "📥",
    "AI 도우미": "🤖",
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    owner TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT '시작 전',
    updated_by TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL,
    author TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    author TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'chat'
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


def _now() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d %H:%M")


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# 처음 한 번: 표 만들기 + 화면 예시 데이터 채우기
# ---------------------------------------------------------------------------

def _seed(conn: sqlite3.Connection, now: str) -> None:
    def ago(minutes: int) -> str:
        return (datetime.now(KST) - timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M")

    items = [
        (
            "월간 법인카드 사용 내역 정리·지출결의",
            "매월 5일까지 전월 카드 사용 내역을 내려받아 증빙을 붙이고 지출결의서를 올립니다. "
            "증빙 파일명은 `날짜_거래처_금액`, 결재선은 팀장 → 본부장 순서입니다.",
            "인계자 1",
            "확인 대기",
            55,
        ),
        (
            "문서 접수·배포 대장 관리",
            "접수 문서에 일련번호를 매겨 대장에 기록하고 관련 부서로 배포합니다. "
            "대장 양식과 공유 폴더 위치는 '문서관리' 폴더에 있습니다.",
            "인계자 2",
            "작업 중",
            120,
        ),
        (
            "주간 회의 일정 조율·회의록 작성",
            "월요일 오전에 주간 회의 시간을 조율해 잡고, 회의록은 템플릿에 맞춰 정리한 뒤 결재를 올립니다.",
            "인계자 3",
            "시작 전",
            180,
        ),
        (
            "거래처·담당자 연락처 정리",
            "주요 거래처와 담당자 연락처를 표로 정리했습니다. 담당자가 바뀌면 '최종 확인일'도 함께 고쳐 주세요.",
            "인계자 1",
            "완료",
            300,
        ),
        (
            "사업비 예산 잔액 확인·다음 달 집행 계획",
            "매월 말 예산 잔액을 확인하고 다음 달 집행 계획과 함께 실장님께 보고합니다. "
            "잔액표는 예산 파일의 '월별' 시트에 있습니다.",
            "인계자 2",
            "시작 전",
            240,
        ),
    ]

    ids: list[int] = []
    for title, detail, owner, status, mins in items:
        cur = conn.execute(
            "INSERT INTO items (title, detail, owner, status, updated_by, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (title, detail, owner, status, owner, ago(mins)),
        )
        ids.append(int(cur.lastrowid))

    seeds_notes = [
        (ids[0], "인수자", "증빙 파일명에서 월 표기는 어떻게 쓰나요? 12월인데 `12`인가요 `2026-12`인가요?", ago(34)),
        (ids[0], "인계자 1", "`2026-12` 형식으로 씁니다. 예: `2026-12_한국사무_32000`", ago(28)),
        (ids[4], "인수자", "잔액표 '월별' 시트는 어느 파일에 있나요?", ago(12)),
    ]
    for item_id, author, body, at in seeds_notes:
        conn.execute(
            "INSERT INTO notes (item_id, author, body, created_at) VALUES (?, ?, ?, ?)",
            (item_id, author, body, at),
        )

    seeds_chat = [
        ("인계자 1", "현황판에 맡은 항목부터 하나씩 올리고 있어요. 궁금한 점은 여기에 남겨 주세요.", ago(50)),
        ("인수자", "넵! 하나씩 확인하면서 질문 올릴게요.", ago(44)),
        ("인계자 2", "문서 접수·배포 대장은 아직 정리 중이에요. 오늘 안으로 '확인 대기'로 올려 둘게요.", ago(20)),
    ]
    for author, body, at in seeds_chat:
        conn.execute(
            "INSERT INTO messages (author, body, created_at, kind) VALUES (?, ?, ?, 'chat')",
            (author, body, at),
        )


def init() -> None:
    """표가 없으면 만들고, 처음 한 번만 예시 데이터를 채운다."""
    conn = _conn()
    try:
        conn.executescript(_SCHEMA)
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT value FROM meta WHERE key = 'seeded'").fetchone()
        if row is None:
            _seed(conn, _now())
            conn.execute("INSERT INTO meta (key, value) VALUES ('seeded', '1')")
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 현황 항목
# ---------------------------------------------------------------------------

def list_items(owner: str | None = None, status: str | None = None) -> list[dict]:
    query = "SELECT * FROM items"
    clauses: list[str] = []
    params: list[str] = []
    if owner and owner != "전체":
        clauses.append("owner = ?")
        params.append(owner)
    if status and status != "전체":
        clauses.append("status = ?")
        params.append(status)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY id"
    conn = _conn()
    try:
        return [dict(r) for r in conn.execute(query, params).fetchall()]
    finally:
        conn.close()


def get_item(item_id: int) -> dict | None:
    conn = _conn()
    try:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def add_item(title: str, detail: str, owner: str, actor: str) -> int:
    conn = _conn()
    try:
        cur = conn.execute(
            "INSERT INTO items (title, detail, owner, status, updated_by, updated_at) "
            "VALUES (?, ?, ?, '시작 전', ?, ?)",
            (title, detail, owner, actor, _now()),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def set_status(item_id: int, status: str, actor: str) -> None:
    conn = _conn()
    try:
        conn.execute(
            "UPDATE items SET status = ?, updated_by = ?, updated_at = ? WHERE id = ?",
            (status, actor, _now(), item_id),
        )
        conn.commit()
    finally:
        conn.close()


def edit_item(item_id: int, title: str, detail: str, owner: str, actor: str) -> None:
    conn = _conn()
    try:
        conn.execute(
            "UPDATE items SET title = ?, detail = ?, owner = ?, updated_by = ?, updated_at = ? WHERE id = ?",
            (title, detail, owner, actor, _now(), item_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_item(item_id: int) -> None:
    conn = _conn()
    try:
        conn.execute("DELETE FROM notes WHERE item_id = ?", (item_id,))
        conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 항목별 메모·질문
# ---------------------------------------------------------------------------

def list_notes(item_id: int) -> list[dict]:
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT * FROM notes WHERE item_id = ? ORDER BY id", (item_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def note_counts() -> dict[int, int]:
    conn = _conn()
    try:
        rows = conn.execute("SELECT item_id, COUNT(*) AS c FROM notes GROUP BY item_id").fetchall()
        return {int(r["item_id"]): int(r["c"]) for r in rows}
    finally:
        conn.close()


def add_note(item_id: int, author: str, body: str) -> None:
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO notes (item_id, author, body, created_at) VALUES (?, ?, ?, ?)",
            (item_id, author, body, _now()),
        )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 전체 채팅
# ---------------------------------------------------------------------------

def add_message(author: str, body: str, kind: str = "chat") -> None:
    conn = _conn()
    try:
        conn.execute(
            "INSERT INTO messages (author, body, created_at, kind) VALUES (?, ?, ?, ?)",
            (author, body, _now(), kind),
        )
        conn.commit()
    finally:
        conn.close()


def list_messages(limit: int = 200) -> list[dict]:
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT * FROM (SELECT * FROM messages ORDER BY id DESC LIMIT ?) ORDER BY id",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# AI에게 건네는 현황판 요약 글
# ---------------------------------------------------------------------------

def board_text(max_chars: int = 7000) -> str:
    lines: list[str] = ["[인수인계 현황판]"]
    for it in list_items():
        lines.append(
            f"- ({it['status']}) {it['title']} | 담당 {it['owner']} | 최근 수정 {it['updated_at']} {it['updated_by']}"
        )
        if it["detail"]:
            lines.append(f"  내용: {it['detail']}")
        for note in list_notes(it["id"]):
            lines.append(f"  메모 — {note['author']} ({note['created_at']}): {note['body']}")
    lines.append("")
    lines.append("[최근 채팅]")
    for msg in list_messages(40):
        lines.append(f"- {msg['author']} ({msg['created_at']}): {msg['body']}")
    return "\n".join(lines)[:max_chars]
