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

# 예시 시드 버전 — 시드 내용을 바꾸면 이 값을 올리면 기존 portal.db의 예시가 한 번 갈린다.
SEED_VERSION = "kwater-2026-12"


def _seed(conn: sqlite3.Connection, now: str) -> None:
    """케이워터기술(주) 경영지원본부 업무 인수인계 예시 (공개 계약 기록 기반)."""
    def ago(minutes: int) -> str:
        return (datetime.now(KST) - timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M")

    items = [
        (
            "'27년 본사 사옥 시설관리(청소) 용역 계약 인계",
            "비제이엠텍(주) 낙찰(50,603,760원, 낙찰률 90.068%). 계약번호 R26TE21104013, 공고번호 R26BK01871745, "
            "계약기간 2027-01-01~2027-12-31(365일). 대상은 본사 7층(1,867.61㎡), 청소원 1인 상주. "
            "착수 전 현장 점검일과 용역업체 현장 담당자 연락처는 확인이 필요합니다.",
            "인계자 1",
            "확인 대기",
            55,
        ),
        (
            "2026년 임직원 직장 단체보험 갱신",
            "한화손해보험 주식회사와 2026년도 계약 체결(309,965,690원, 계약번호 R26TE14637823, 365일, 임직원 910명). "
            "3년 연속 갱신으로 보험료가 2024년 287,209,710원 → 2026년 309,965,690원으로 올랐습니다. "
            "2027년도 갱신 전 가입인원·보장한도 확정이 필요합니다.",
            "인계자 2",
            "작업 중",
            120,
        ),
        (
            "'26년 클라우드(IaaS) 서비스 임차 및 ERP 연차 기능 개발",
            "엔클라우드24 주식회사와 '26년 클라우드(IaaS) 임차 계약(322,670,000원, 계약번호 R26TE13491580, 365일, 2027-03-31 종료). "
            "(주)영림원소프트랩 ERP 연차 기능 추가 개발(19,500,000원, 계약번호 R26TE17280535, 30일)은 2026-08-14 체결. "
            "재계약 일정과 검수·잔금 지급 여부를 확인해야 합니다.",
            "인계자 3",
            "작업 중",
            180,
        ),
        (
            "경영지원본부 업무인계·인수서(별지 제12호서식) 취합",
            "행정 효율과 협업 촉진에 관한 규정 시행규칙 [별지 제12호서식] 기준으로 경영지원본부의 "
            "1. 업무현황 / 2. 관련 문서 현황 / 3. 주요 물품 및 예산 / 4. 그 밖의 참고사항을 취합합니다. "
            "빈서식·작성예시·공개계약 대장(xlsx)을 기준으로 부서별 보완 후 서명·입회 절차를 진행합니다.",
            "인계자 1",
            "시작 전",
            300,
        ),
        (
            "자회사·협력사 ESG 행동 규범 서류 관리",
            "협력사와 계약 체결·갱신 시 ESG 행동 규범 서약서 징구 여부를 계약대장과 대조해 관리합니다. "
            "2024~2026년 공개 계약 상대자 13개사 목록은 공개계약 대장에서 확인할 수 있습니다.",
            "인계자 2",
            "완료",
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
        (ids[0], "인수자", "'27년 청소 용역 착수 전 현장 점검일은 언제로 잡혀 있나요? 비제이엠텍(주) 현장 담당자 연락처도 알려 주세요.", ago(34)),
        (ids[0], "인계자 1", "현장 점검일은 용역업체와 조율 중이라 아직 확정 전이에요. 확정되면 여기에 남길게요.", ago(28)),
        (ids[1], "인수자", "2027년도 단체보험 갱신 공고는 언제 예정인가요?", ago(16)),
        (ids[2], "인계자 3", "'26년 클라우드 계약은 2027-03-31까지예요. 재계약 공고 전에 사용량 실사가 먼저 필요합니다.", ago(10)),
        (ids[3], "인수자", "작성예시 문서에 남긴 '추후 기재' 항목은 담당자가 직접 채우면 되나요?", ago(5)),
    ]
    for item_id, author, body, at in seeds_notes:
        conn.execute(
            "INSERT INTO notes (item_id, author, body, created_at) VALUES (?, ?, ?, ?)",
            (item_id, author, body, at),
        )

    seeds_chat = [
        ("인계자 1", "경영지원본부 인수인계 현황판에 공개 계약 기록 기준 5개 항목부터 올렸어요. 궁금한 점은 여기에 남겨 주세요.", ago(50)),
        ("인수자", "넵! '27년 청소 용역·단체보험·클라우드부터 보면서 질문 올릴게요.", ago(44)),
        ("인계자 2", "단체보험·ESG 서류 쪽은 아직 정리 중이라 오늘 안으로 '확인 대기'로 올려 둘게요.", ago(20)),
    ]
    for author, body, at in seeds_chat:
        conn.execute(
            "INSERT INTO messages (author, body, created_at, kind) VALUES (?, ?, ?, 'chat')",
            (author, body, at),
        )


def init() -> None:
    """표가 없으면 만들고, 처음 한 번(또는 시드 버전이 바뀐 때) 예시 데이터를 채운다."""
    conn = _conn()
    try:
        conn.executescript(_SCHEMA)
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT value FROM meta WHERE key = 'seed_version'").fetchone()
        if row is None or row["value"] != SEED_VERSION:
            already = conn.execute("SELECT 1 FROM meta WHERE key = 'seeded'").fetchone()
            if already is not None:
                # 예전 예시 데이터는 새 시드로 한 번 갈아 끼운다.
                conn.execute("DELETE FROM notes")
                conn.execute("DELETE FROM messages")
                conn.execute("DELETE FROM items")
                conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('items', 'notes', 'messages')")
            _seed(conn, _now())
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('seeded', '1')")
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('seed_version', ?)", (SEED_VERSION,))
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
