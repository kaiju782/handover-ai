"""
폴더 문서 검색·일괄 수정 (folder_doc_tool/app.py)
==================================================
독립 실행형 개인용 업무 도구 — 사내 포털(portal_home.py)·대시보드(dashboard.py)와
별개의 Streamlit 앱입니다. (메인 포털 사이드바 메뉴에는 넣지 않습니다.)

실행 예:
    python3 -m streamlit run work/folder_doc_tool/app.py \
        --server.headless true --server.port 18502 --browser.gatherUsageStats false

기능
  1) 폴더 스캔        : 지정한 폴더의 .docx / .xlsx / .txt / .hwpx 파일을 한 번에 스캔해
                        파일 목록·크기·구조(문단·표·시트·줄) 요약을 보여 준다.
  2) 폴더 전체 검색   : 키워드가 어느 파일의 몇 번째 문단 / 표 셀 / 시트 셀 / 줄에 있는지
                        위치와 문맥(키워드 강조)을 목록으로 보여 준다.
  3) 일괄 수정        : 찾을 단어 → 바꿀 단어의 변경 위치를 먼저 미리보기로 보여 주고,
                        [일괄 수정 실행] 시 원본을 _backup_날짜 폴더에 백업한 뒤 제자리 수정
                        (또는 출력 폴더에 수정본 저장)하고, 수정 파일 수·변경 건수를 보고한다.

지원 형식별 처리
  - DOCX : python-docx. 본문 문단 / 표 셀 / 머리글·바닥글의 <w:t> 텍스트 노드 단위로
           찾아 바꾼다. 여러 run 에 걸쳐 쪼개진 단어도 문단 단위로 합쳐서 바꾸며,
           글자 서식(run)은 최대한 유지한다.
  - XLSX : openpyxl. 문자열 셀 값을 시트·셀 좌표(예: 요약!A39) 단위로 찾아 바꾼다.
  - TXT  : 줄 단위. UTF-8(BOM 포함) / CP949 인코딩을 자동 판별해 그대로 저장한다.
  - HWPX : ZIP+OWPML XML. Contents/section*.xml 의 <hp:p> 문단 안 <hp:t> 텍스트를
           문단 단위로 합쳐서 바꾼 뒤 ZIP 구조(mimetype 저장 방식 포함)를 그대로 유지해 쓴다.
"""

from __future__ import annotations

import html
import io
import os
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

import openpyxl
import streamlit as st
from docx import Document
from docx.oxml.ns import qn
from lxml import etree

# ---------------------------------------------------------------------------
# 상수
# ---------------------------------------------------------------------------

APP_DIR = Path(__file__).resolve().parent
WORK_DIR = APP_DIR.parent
DEFAULT_FOLDER = WORK_DIR / "kwater-sample-docs-demo"
FALLBACK_FOLDER = WORK_DIR / "kwater-sample-docs"

SUPPORTED_EXTS = [".docx", ".xlsx", ".txt", ".hwpx"]
EXT_ORDER = ["docx", "xlsx", "txt", "hwpx"]
BACKUP_PREFIX = "_backup_"

MODE_BACKUP_LABEL = "원본 백업 후 제자리 수정 (권장)"
MODE_OUTPUT_LABEL = "출력 폴더에 수정본 저장 (원본 유지)"

DEFAULT_SEARCH = "추후 기재"
DEFAULT_REPLACE = "확인 완료 (2026-12-22 점검 예정)"

HERO_HTML = """
<div class="hero">
  <div class="hero-badge">개인용 업무 도구 · 독립 실행형 (사내 포털·대시보드와 별도)</div>
  <h1>🔍 폴더 문서 검색 · 일괄 수정</h1>
  <p>폴더 안의 <b>DOCX · XLSX · TXT · HWPX</b> 문서를 한 번에 스캔하고, 키워드가 들어 있는 정확한 위치
  (문단 · 표 셀 · 시트 셀 · 줄)를 찾아 <b>미리보기 후</b> 안전하게 일괄 수정합니다.</p>
</div>
"""

SECTION1_HTML = """
<div class="sec-head"><span class="step">1</span>
  <div><h2>폴더 스캔</h2><p>대상 폴더의 문서를 한 번에 읽어 파일 목록 · 크기 · 읽힌 구조를 정리합니다.</p></div>
</div>
"""

SECTION2_HTML = """
<div class="sec-head"><span class="step">2</span>
  <div><h2>폴더 전체 키워드 검색</h2><p>어느 파일의 몇 번째 문단 · 표 셀 · 시트 셀 · 줄에 들어 있는지 한눈에 보여 줍니다.</p></div>
</div>
"""

SECTION3_HTML = """
<div class="sec-head"><span class="step">3</span>
  <div><h2>일괄 수정 미리보기 &amp; 안전 적용</h2><p>바뀔 위치를 먼저 확인한 뒤 실행합니다. 실행 시 원본을 백업하거나 출력 폴더에만 수정본을 저장합니다.</p></div>
</div>
"""

CSS = """
html, body, [class*="css"] { font-family: "Pretendard","Noto Sans KR","Noto Sans CJK KR","Malgun Gothic","Apple SD Gothic Neo",sans-serif; }
#MainMenu, footer, header[data-testid="stHeader"] { visibility:hidden; height:0; }
[data-testid="stToolbar"] { display:none; }
.block-container { padding-top: 0.85rem !important; padding-bottom: 2.0rem !important; max-width: 1560px; }
[data-testid="stVerticalBlock"] { gap: 0.55rem; }
[data-testid="stSidebar"] { background:#f6f8fc; border-right:1px solid #e1e8f2; }
div[data-testid="stHtml"] { margin: 0; }
/* hero */
.hero { background: linear-gradient(135deg,#0f2c5c 0%,#1b55ad 55%,#2e7de1 100%); border-radius:18px; padding:16px 28px 15px; color:#fff; box-shadow:0 8px 24px rgba(18,60,140,.20); }
.hero-badge { display:inline-block; background:rgba(255,255,255,.15); border:1px solid rgba(255,255,255,.38); color:#eaf2ff; padding:2px 11px; border-radius:999px; font-size:.74rem; font-weight:600; letter-spacing:.01em; margin-bottom:6px; }
.hero h1 { color:#fff !important; font-size:1.56rem !important; font-weight:700; margin:0 0 5px 0 !important; padding:0 !important; letter-spacing:-.02em; line-height:1.25; }
.hero p { margin:0; color:#d8e6ff; font-size:.9rem; line-height:1.5; }
.hero p b { color:#fff; }
/* section head */
.sec-head { display:flex; align-items:center; gap:12px; margin:5px 0 0 0; }
.sec-head .step { width:30px; height:30px; border-radius:9px; background:#1f5fbf; color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:.98rem; flex:none; box-shadow:0 2px 6px rgba(31,95,191,.3); }
.sec-head h2 { font-size:1.09rem !important; font-weight:700; color:#0f2c5c; margin:0 !important; padding:0 !important; line-height:1.3; letter-spacing:-.01em; }
.sec-head p { margin:0 0 0 0; color:#6b7280; font-size:.79rem; }
/* kpi */
.kpis { display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:10px; }
.kpi { background:#fff; border:1px solid #e1e8f2; border-radius:12px; padding:8px 14px 7px; box-shadow:0 1px 3px rgba(15,44,92,.05); }
.kpi span { display:block; color:#6b7280; font-size:.75rem; font-weight:600; }
.kpi b { display:block; color:#0f2c5c; font-size:1.22rem; font-weight:700; line-height:1.28; margin-top:0; letter-spacing:-.01em; }
.kpi small { display:block; color:#7b8794; font-size:.70rem; margin-top:0; }
/* tables */
table.fd { width:100%; border-collapse:separate; border-spacing:0; background:#fff; border:1px solid #dfe7f2; border-radius:12px; overflow:hidden; font-size:.83rem; box-shadow:0 1px 3px rgba(15,44,92,.05); }
table.fd thead th { background:#eef3fb; color:#274472; font-weight:700; text-align:left; padding:7px 11px; border-bottom:1px solid #d6e2f3; font-size:.76rem; white-space:nowrap; }
table.fd tbody td { padding:5px 11px; border-bottom:1px solid #edf1f7; vertical-align:middle; color:#1f2937; line-height:1.42; font-size:.82rem; }
table.fd tbody tr:last-child td { border-bottom:none; }
table.fd tbody tr:nth-child(even) td { background:#fafcff; }
table.fd td.num, table.fd th.num { text-align:center; width:44px; color:#8792a2; font-variant-numeric:tabular-nums; }
table.fd td.right, table.fd th.right { text-align:right; white-space:nowrap; font-variant-numeric:tabular-nums; }
.fname { font-weight:600; color:#111827; word-break:keep-all; }
.loc { color:#1f4fa8; font-weight:600; white-space:nowrap; }
.snippet { color:#374151; }
.muted { color:#6b7280; }
.err-inline { color:#b42318; font-size:.76rem; margin-top:1px; }
.ext-pill { display:inline-block; padding:1px 7px; border-radius:5px; font-size:.67rem; font-weight:700; letter-spacing:.02em; margin-right:5px; vertical-align:1px; }
.ext-docx { background:#e3edff; color:#1a4fba; }
.ext-xlsx { background:#def5e7; color:#13723f; }
.ext-txt  { background:#eceef2; color:#4b5563; }
.ext-hwpx { background:#ffedd8; color:#b45309; }
mark { background:#fff0a6; color:#7a4b00; padding:0 2px; border-radius:3px; font-weight:600; }
mark.old { background:#ffe1e1; color:#b42318; text-decoration:line-through; }
span.new { background:#d9f7e4; color:#0f6b3a; padding:0 3px; border-radius:3px; font-weight:600; }
table.fd.col-files th:nth-child(2), table.fd.col-files td:nth-child(2) { width:33%; white-space:nowrap; }
table.fd.col-files th:nth-child(5), table.fd.col-files td:nth-child(5),
table.fd.col-files th:nth-child(6), table.fd.col-files td:nth-child(6) { white-space:nowrap; }
table.fd.col-search th:nth-child(1), table.fd.col-search td:nth-child(1) { width:44px; }
table.fd.col-search th:nth-child(2), table.fd.col-search td:nth-child(2) { width:33%; white-space:nowrap; }
table.fd.col-search th:nth-child(3), table.fd.col-search td:nth-child(3) { width:17%; }
table.fd.col-preview th:nth-child(1), table.fd.col-preview td:nth-child(1) { width:44px; }
table.fd.col-preview th:nth-child(2), table.fd.col-preview td:nth-child(2) { width:30%; white-space:nowrap; }
table.fd.col-preview th:nth-child(3), table.fd.col-preview td:nth-child(3) { width:29%; }
table.fd.col-preview th:nth-child(4), table.fd.col-preview td:nth-child(4) { width:38%; }
.loc-sub { color:#1f4fa8; font-weight:600; font-size:.75rem; margin-top:0; line-height:1.35; }
table.fd.col-preview tbody td { padding:4px 11px; }
/* notices */
.notice { border-radius:12px; padding:9px 15px; font-size:.85rem; line-height:1.5; margin-top:1px; }
.notice.amber { background:#fff8e6; border:1px solid #f3d58b; color:#7a4a00; }
.notice.amber b { color:#6b3e00; }
.notice.blue { background:#eef4ff; border:1px solid #c8d9f7; color:#22457f; }
.notice.red { background:#fdeeee; border:1px solid #f3c3c3; color:#8f1d1d; }
.chips { margin-top:6px; display:flex; flex-wrap:wrap; gap:6px; }
.chip { background:#fff; border:1px solid #e3d3a8; color:#6b4a00; padding:2px 9px; border-radius:999px; font-size:.75rem; font-weight:600; }
.chip .g { color:#6b7280; font-weight:500; }
/* done card */
.done { background:linear-gradient(135deg,#f1fbf4 0%,#ffffff 70%); border:1px solid #a9e2bd; border-radius:14px; padding:15px 20px 13px; box-shadow:0 2px 8px rgba(16,120,60,.08); }
.done-head { display:flex; align-items:center; gap:11px; }
.done-icon { width:34px; height:34px; border-radius:50%; background:#18a058; color:#fff; display:flex; align-items:center; justify-content:center; font-size:1.05rem; font-weight:700; flex:none; }
.done-title { font-size:1.1rem; font-weight:700; color:#0c5c33; line-height:1.25; }
.done-sub { color:#4b6b58; font-size:.81rem; margin-top:1px; }
.done-kpis { display:grid; grid-template-columns: repeat(4, 1fr); gap:9px; margin-top:11px; }
.done-kpis div { background:#fff; border:1px solid #cbead6; border-radius:10px; padding:7px 12px; }
.done-kpis span { display:block; color:#5c7a68; font-size:.72rem; font-weight:600; }
.done-kpis b { display:block; color:#0c5c33; font-size:1.16rem; font-weight:700; line-height:1.3; }
.done-files { margin-top:9px; display:flex; flex-wrap:wrap; gap:6px; }
.done-files .chip { background:#fff; border-color:#bfe6cd; color:#0f6b3a; }
.done-note { margin-top:8px; color:#4b6b58; font-size:.79rem; }
.done-note code { background:#e9f7ee; color:#0c5c33; padding:1px 6px; border-radius:5px; font-size:.77rem; }
.mini-head { font-size:.86rem; font-weight:700; color:#274472; margin:8px 0 0 0; display:flex; align-items:center; gap:7px; }
.mini-head .cnt { color:#6b7280; font-weight:600; font-size:.77rem; }
.hint-inline { color:#6b7280; font-size:.81rem; padding:6px 2px; }
.hint-inline.ok { color:#0c5c33; font-weight:600; }
/* streamlit widget tweaks */
[data-testid="stTextInput"] input { border-radius:9px; font-size:.92rem; }
[data-testid="stSelectbox"] > div > div { border-radius:9px; }
.stButton > button, .stFormSubmitButton > button { border-radius:9px; font-weight:600; min-height:40px; }
[data-testid="stSidebar"] h3 { font-size:.95rem; color:#0f2c5c; margin-bottom:6px; padding-bottom:4px; border-bottom:1px solid #e1e8f2; }
.side-note { font-size:.78rem; color:#6b7280; line-height:1.55; }
.side-stat { background:#fff; border:1px solid #e1e8f2; border-radius:10px; padding:9px 12px; font-size:.82rem; color:#0f2c5c; line-height:1.45; }
.side-stat b { color:#1f5fbf; }
"""


# ---------------------------------------------------------------------------
# 공통 유틸
# ---------------------------------------------------------------------------

def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def fmt_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.2f} MB"


def display_path(p) -> str:
    p = str(p)
    ws = "/workspace/"
    return p[len(ws):] if p.startswith(ws) else p


def resolve_folder(s: str) -> Path:
    s = (s or "").strip()
    if not s:
        return Path("")
    return Path(s).expanduser().resolve()


def pick_default_folder() -> Path:
    """작업 공간(work/)과 저장소(tools/folder_doc_tool) 어느 쪽에서 실행해도 기본 폴더를 찾는다."""
    repo_root = APP_DIR.parents[1] if len(APP_DIR.parents) > 1 else APP_DIR
    candidates = [
        WORK_DIR / "kwater-sample-docs-demo",
        repo_root / "work" / "kwater-sample-docs-demo",
        repo_root / "samples" / "kwater",
        FALLBACK_FOLDER,
    ]
    for c in candidates:
        if c.is_dir():
            return c
    return FALLBACK_FOLDER


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def find_spans(text: str, find: str) -> list[tuple[int, int]]:
    """Non-overlapping occurrences of find in text (left to right)."""
    spans: list[tuple[int, int]] = []
    if not find:
        return spans
    start = 0
    while True:
        i = text.find(find, start)
        if i < 0:
            break
        spans.append((i, i + len(find)))
        start = i + len(find)
    return spans


def replace_across_texts(texts: list[str], find: str, repl: str) -> tuple[list[str], int]:
    """Replace find → repl across a list of text nodes (e.g. one paragraph's runs).

    Matches that cross node boundaries are also replaced: the replacement goes into
    the node where the match begins, untouched characters stay in their own node,
    so per-run formatting of the rest of the paragraph is preserved.
    """
    if not texts or not find:
        return texts, 0
    full = "".join(texts)
    spans = find_spans(full, find)
    if not spans:
        return texts, 0
    owner: list[int] = []
    for i, t in enumerate(texts):
        owner.extend([i] * len(t))
    res = [""] * len(texts)
    cursor = 0
    for s, e in spans + [(len(full), len(full))]:
        for k in range(cursor, s):
            res[owner[k]] += full[k]
        if s < len(full):
            res[owner[s]] += repl
        cursor = e
    return res, len(spans)


def snippet_html(text: str, pos: int, qlen: int, replacement: str | None = None,
                 show_old: bool = False, radius: int = 26, post_radius: int | None = None) -> str:
    """Small context snippet around a match, with escaped HTML highlighting."""
    if post_radius is None:
        post_radius = radius
    clean = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    n = len(text)
    start = max(0, pos - radius)
    if start > 0:
        # 시작이 단어 중간이면 다음 공백 뒤부터 보여 준다 (앞 단어 조각 제거)
        sp = clean.find(" ", start, pos)
        if sp != -1:
            start = sp + 1
    end = min(n, pos + qlen + post_radius)
    if end < n:
        sp = clean.rfind(" ", pos + qlen, end)
        if sp != -1 and sp - (pos + qlen) >= 4:
            end = sp
    pre = ("… " if start > 0 else "") + clean[start:pos]
    orig = clean[pos:pos + qlen]
    post = clean[pos + qlen:end] + (" …" if end < n else "")
    if replacement is None:
        return f'{esc(pre)}<mark>{esc(orig)}</mark>{esc(post)}'
    if show_old:
        return (f'{esc(pre)}<mark class="old">{esc(orig)}</mark>'
                f' <span class="arrow">→</span> <span class="new">{esc(replacement)}</span>{esc(post)}')
    return f'{esc(pre)}<span class="new">{esc(replacement)}</span>{esc(post)}'


# ---------------------------------------------------------------------------
# 파일 순회
# ---------------------------------------------------------------------------

def iter_files(folder: Path, include_sub: bool = True) -> list[Path]:
    folder = Path(folder)
    if not folder.is_dir():
        return []
    out: list[Path] = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not d.startswith("_"))
        if not include_sub:
            dirs[:] = []
        for fn in sorted(files):
            if fn.startswith(".") or fn.startswith("~$"):
                continue
            p = Path(root) / fn
            if p.suffix.lower() in SUPPORTED_EXTS:
                out.append(p)
    return out


# ---------------------------------------------------------------------------
# TXT
# ---------------------------------------------------------------------------

def read_text_file(path) -> tuple[str, str]:
    """Decode text bytes and report the encoding to write back with (BOM-aware)."""
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError:
            pass
    for enc in ("utf-8", "cp949"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8"


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------

def docx_para_nodes(p_el) -> list:
    """<w:t> nodes belonging directly to this paragraph (not to a nested text box)."""
    out = []
    p_tag = qn("w:p")
    for t in p_el.iter(qn("w:t")):
        anc = t.getparent()
        while anc is not None and anc.tag != p_tag:
            anc = anc.getparent()
        if anc is p_el:
            out.append(t)
    return out


def docx_count_cells(tables) -> int:
    n = 0
    for tbl in tables:
        for row in tbl.rows:
            seen = []
            for cell in row.cells:
                if any(cell._tc is s for s in seen):
                    continue
                seen.append(cell._tc)
                n += 1
                if cell.tables:
                    n += docx_count_cells(cell.tables)
    return n


def docx_units(doc):
    """Yield dicts: {kind, location, text, nodes} for every searchable text unit."""
    for i, p in enumerate(doc.paragraphs, 1):
        nodes = docx_para_nodes(p._p)
        text = "".join(t.text or "" for t in nodes)
        yield {"kind": "문단", "location": f"본문 문단 {i}", "text": text, "nodes": nodes}

    table_no = [0]

    def walk(tables, prefix=""):
        for tbl in tables:
            table_no[0] += 1
            tno = table_no[0]
            for ri, row in enumerate(tbl.rows, 1):
                seen = []
                ci = 0
                for cell in row.cells:
                    if any(cell._tc is s for s in seen):
                        continue
                    seen.append(cell._tc)
                    ci += 1
                    paras = cell.paragraphs
                    multi = len(paras) > 1
                    for pi, p in enumerate(paras, 1):
                        nodes = docx_para_nodes(p._p)
                        text = "".join(t.text or "" for t in nodes)
                        loc = f"{prefix}표 {tno} · {ri}행 {ci}열" + (f" · 문단 {pi}" if multi else "")
                        yield {"kind": "표 셀", "location": loc, "text": text, "nodes": nodes}
                    if cell.tables:
                        yield from walk(cell.tables, prefix=f"{prefix}표 {tno} · {ri}행 {ci}열 > ")

    yield from walk(doc.tables)

    for si, sec in enumerate(doc.sections, 1):
        try:
            for i, p in enumerate(sec.header.paragraphs, 1):
                nodes = docx_para_nodes(p._p)
                text = "".join(t.text or "" for t in nodes)
                if text.strip():
                    yield {"kind": "머리글", "location": f"머리글 {si} · 문단 {i}", "text": text, "nodes": nodes}
            for i, p in enumerate(sec.footer.paragraphs, 1):
                nodes = docx_para_nodes(p._p)
                text = "".join(t.text or "" for t in nodes)
                if text.strip():
                    yield {"kind": "바닥글", "location": f"바닥글 {si} · 문단 {i}", "text": text, "nodes": nodes}
        except Exception:
            continue


def docx_replace_nodes(nodes, find: str, repl: str) -> int:
    texts = [t.text or "" for t in nodes]
    new_texts, count = replace_across_texts(texts, find, repl)
    if count:
        for t, nt in zip(nodes, new_texts):
            if (t.text or "") != nt:
                t.text = nt
                if nt != nt.strip():
                    t.set(qn("xml:space"), "preserve")
    return count


# ---------------------------------------------------------------------------
# HWPX (OWPML)
# ---------------------------------------------------------------------------

def _local(el) -> str:
    if not isinstance(el.tag, str):
        return ""
    try:
        return etree.QName(el).localname
    except Exception:
        return ""


def hwpx_section_names(zf: zipfile.ZipFile) -> list[str]:
    return sorted(n for n in zf.namelist() if n.startswith("Contents/section") and n.endswith(".xml"))


def hwpx_paragraph_items(root):
    """[(text_nodes, text)] for paragraphs that have direct <hp:t> text (non-blank)."""
    items = []
    for p in root.iter():
        if _local(p) != "p":
            continue
        ts = []
        for t in p.iter():
            if _local(t) != "t":
                continue
            anc = t.getparent()
            while anc is not None and _local(anc) != "p":
                anc = anc.getparent()
            if anc is p:
                ts.append(t)
        if not ts:
            continue
        text = "".join(t.text or "" for t in ts)
        if text.strip():
            items.append((ts, text))
    return items


def hwpx_units_from_xml(xml_bytes: bytes, prefix: str = ""):
    root = etree.fromstring(xml_bytes)
    for no, (ts, text) in enumerate(hwpx_paragraph_items(root), 1):
        yield {"kind": "문단", "location": f"{prefix}문단 {no}", "text": text, "nodes": ts}


def hwpx_replace_items(ts, find: str, repl: str) -> int:
    texts = [t.text or "" for t in ts]
    new_texts, count = replace_across_texts(texts, find, repl)
    if count:
        for t, nt in zip(ts, new_texts):
            if (t.text or "") != nt:
                t.text = nt
    return count


# ---------------------------------------------------------------------------
# 스캔
# ---------------------------------------------------------------------------

def scan_file(path: Path, rel: str) -> dict:
    ext = path.suffix.lower().lstrip(".")
    stt = path.stat()
    info = {
        "file": rel, "ext": ext, "size": stt.st_size,
        "mtime": datetime.fromtimestamp(stt.st_mtime).strftime("%Y-%m-%d %H:%M"),
        "units": 0, "summary": "", "error": None,
        "tables": 0, "cells": 0, "sheets": 0, "lines": 0,
    }
    try:
        if ext == "docx":
            doc = Document(str(path))
            body_paras = sum(1 for p in doc.paragraphs if p.text.strip())
            tables = len(doc.tables)
            cells = docx_count_cells(doc.tables)
            units = sum(1 for u in docx_units(doc) if u["text"].strip())
            info["summary"] = f"문단 {body_paras} · 표 {tables} · 셀 {cells}"
            info["units"] = units
            info["tables"] = tables
            info["cells"] = cells
        elif ext == "xlsx":
            wb = openpyxl.load_workbook(str(path), read_only=True, data_only=False)
            names = list(wb.sheetnames)
            n_cells = 0
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    n_cells += sum(1 for v in row if v not in (None, ""))
            wb.close()
            info["summary"] = f"시트 {len(names)} · 값 {n_cells}셀"
            info["units"] = n_cells
            info["sheets"] = len(names)
            info["cells"] = n_cells
        elif ext == "txt":
            text, _enc = read_text_file(path)
            lines = text.splitlines()
            info["summary"] = f"텍스트 {len(lines)}줄"
            info["units"] = len(lines)
            info["lines"] = len(lines)
        elif ext == "hwpx":
            with zipfile.ZipFile(path) as zf:
                secs = hwpx_section_names(zf)
                n_units = 0
                n_tbl = 0
                n_tc = 0
                for sn in secs:
                    xml = zf.read(sn)
                    n_units += len(list(hwpx_units_from_xml(xml)))
                    root = etree.fromstring(xml)
                    n_tbl += sum(1 for el in root.iter() if _local(el) == "tbl")
                    n_tc += sum(1 for el in root.iter() if _local(el) == "tc")
                info["summary"] = f"문단 {n_units}" + (f" · 표 {n_tbl} · 셀 {n_tc}" if n_tbl else "")
                info["units"] = n_units
                info["tables"] = n_tbl
                info["cells"] = n_tc
    except Exception as exc:  # noqa: BLE001
        info["error"] = str(exc)[:200]
        info["summary"] = "읽기 오류"
    return info


def scan_folder(folder: Path, include_sub: bool = True) -> dict:
    folder = Path(folder)
    if not str(folder) or not folder.is_dir():
        return {"folder": str(folder), "error": f"폴더를 찾을 수 없습니다: {folder}", "at": now_str(),
                "files": [], "count": 0, "total_size": 0, "total_units": 0, "ext_counts": {},
                "tables": 0, "cells": 0, "sheets": 0, "lines": 0}
    files = []
    for path in iter_files(folder, include_sub):
        rel = path.relative_to(folder).as_posix()
        files.append(scan_file(path, rel))
    ext_counts: dict[str, int] = {}
    for f in files:
        ext_counts[f["ext"]] = ext_counts.get(f["ext"], 0) + 1
    return {
        "folder": str(folder), "include_sub": include_sub, "at": now_str(),
        "files": files, "count": len(files),
        "total_size": sum(f["size"] for f in files),
        "total_units": sum(f["units"] for f in files),
        "ext_counts": ext_counts,
        "tables": sum(f["tables"] for f in files),
        "cells": sum(f["cells"] for f in files),
        "sheets": sum(f["sheets"] for f in files),
        "lines": sum(f["lines"] for f in files),
        "error": None,
    }


# ---------------------------------------------------------------------------
# 검색 · 변경 수집
# ---------------------------------------------------------------------------

def collect_file_changes(path: Path, rel: str, find: str) -> list[dict]:
    """All occurrences of find in one file (one dict per occurrence), read-only."""
    ext = path.suffix.lower()
    changes: list[dict] = []

    def add(ext_name, location, kind, text, pos):
        changes.append({
            "file": rel, "ext": ext_name, "location": location, "kind": kind,
            "text": text, "pos": pos, "qlen": len(find),
        })

    if ext == ".docx":
        doc = Document(str(path))
        for unit in docx_units(doc):
            for s, _e in find_spans(unit["text"], find):
                add("docx", unit["location"], unit["kind"], unit["text"], s)
    elif ext == ".xlsx":
        wb = openpyxl.load_workbook(str(path), data_only=False)
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    v = cell.value
                    if not isinstance(v, str) or v.startswith("="):
                        continue
                    for s, _e in find_spans(v, find):
                        add("xlsx", f"{ws.title}!{cell.coordinate}", "셀", v, s)
        wb.close()
    elif ext == ".txt":
        text, _enc = read_text_file(path)
        for li, line in enumerate(text.splitlines(), 1):
            for s, _e in find_spans(line, find):
                add("txt", f"{li}번째 줄", "줄", line, s)
    elif ext == ".hwpx":
        with zipfile.ZipFile(path) as zf:
            secs = hwpx_section_names(zf)
            for idx, sn in enumerate(secs, 1):
                prefix = f"구역 {idx} · " if len(secs) > 1 else ""
                for unit in hwpx_units_from_xml(zf.read(sn), prefix):
                    for s, _e in find_spans(unit["text"], find):
                        add("hwpx", unit["location"], "문단", unit["text"], s)
    return changes


def search_folder(folder: Path, include_sub: bool, query: str) -> dict:
    folder = Path(folder)
    files = iter_files(folder, include_sub)
    matches: list[dict] = []
    errors: list[dict] = []
    hit_files: set[str] = set()
    for path in files:
        rel = path.relative_to(folder).as_posix()
        try:
            ch = collect_file_changes(path, rel, query)
        except Exception as exc:  # noqa: BLE001
            errors.append({"file": rel, "error": str(exc)})
            continue
        for c in ch:
            matches.append(c)
            hit_files.add(rel)
    return {
        "query": query, "folder": str(folder), "matches": matches, "total": len(matches),
        "files_total": len(files), "files_hit": len(hit_files),
        "errors": errors, "at": now_str(),
    }


# ---------------------------------------------------------------------------
# 미리보기 · 적용
# ---------------------------------------------------------------------------

def build_preview(folder: Path, include_sub: bool, find: str, repl: str) -> dict:
    folder = Path(folder).resolve()
    files = iter_files(folder, include_sub)
    changes: list[dict] = []
    per_file: dict[str, int] = {}
    errors: list[dict] = []
    for path in files:
        rel = path.relative_to(folder).as_posix()
        try:
            ch = collect_file_changes(path, rel, find)
        except Exception as exc:  # noqa: BLE001
            errors.append({"file": rel, "error": str(exc)})
            continue
        if ch:
            for c in ch:
                c["replace"] = repl
            changes.extend(ch)
            per_file[rel] = per_file.get(rel, 0) + len(ch)
    return {
        "folder": str(folder), "include_sub": include_sub, "find": find, "replace": repl,
        "changes": changes, "per_file": per_file, "total": len(changes),
        "modified_files": len(per_file), "errors": errors, "at": now_str(),
    }


def write_replaced_file(src: Path, dst: Path, find: str, repl: str) -> int:
    """Read src, replace find→repl, and write the result bytes to dst. Returns count."""
    src = Path(src)
    dst = Path(dst)
    ext = src.suffix.lower()
    dst.parent.mkdir(parents=True, exist_ok=True)

    if ext == ".docx":
        doc = Document(str(src))
        count = 0
        for unit in docx_units(doc):
            count += docx_replace_nodes(unit["nodes"], find, repl)
        buf = io.BytesIO()
        doc.save(buf)
        dst.write_bytes(buf.getvalue())
        return count

    if ext == ".xlsx":
        wb = openpyxl.load_workbook(str(src), data_only=False)
        count = 0
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    v = cell.value
                    if not isinstance(v, str) or v.startswith("="):
                        continue
                    if find in v:
                        count += v.count(find)
                        cell.value = v.replace(find, repl)
        buf = io.BytesIO()
        wb.save(buf)
        wb.close()
        dst.write_bytes(buf.getvalue())
        return count

    if ext == ".txt":
        text, enc = read_text_file(src)
        count = text.count(find)
        if count:
            text = text.replace(find, repl)
        dst.write_bytes(text.encode(enc))
        return count

    if ext == ".hwpx":
        data = src.read_bytes()
        zin = zipfile.ZipFile(io.BytesIO(data), "r")
        out = io.BytesIO()
        zout = zipfile.ZipFile(out, "w")
        count = 0
        section_names = set(hwpx_section_names(zin))
        for info in zin.infolist():
            raw = zin.read(info.filename)
            if info.filename in section_names:
                root = etree.fromstring(raw)
                for ts, _text in hwpx_paragraph_items(root):
                    count += hwpx_replace_items(ts, find, repl)
                raw = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif info.filename == "Preview/PrvText.txt":
                try:
                    s = raw.decode("utf-8")
                    if find in s:
                        raw = s.replace(find, repl).encode("utf-8")
                except Exception:
                    pass
            zout.writestr(info, raw)
        zout.close()
        zin.close()
        dst.write_bytes(out.getvalue())
        return count

    raise ValueError(f"지원하지 않는 형식: {ext}")


def _unique_dir(base: Path) -> Path:
    if not base.exists():
        return base
    i = 2
    while True:
        cand = base.with_name(f"{base.name}-{i}")
        if not cand.exists():
            return cand
        i += 1


def apply_replace(folder: Path, include_sub: bool, find: str, repl: str, mode: str) -> dict:
    folder = Path(folder).resolve()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    files = iter_files(folder, include_sub)
    plans = []
    errors: list[dict] = []
    for path in files:
        rel = path.relative_to(folder).as_posix()
        try:
            ch = collect_file_changes(path, rel, find)
        except Exception as exc:  # noqa: BLE001
            errors.append({"file": rel, "error": str(exc)})
            continue
        if ch:
            for c in ch:
                c["replace"] = repl
            plans.append({"path": path, "rel": rel, "changes": ch})

    result = {
        "ok": True, "mode": mode, "folder": str(folder), "find": find, "replace": repl,
        "at": now_str(), "modified_files": 0, "changed_count": 0, "changes": [],
        "per_file": {}, "backup_dir": None, "output_dir": None, "remaining": None, "errors": errors,
    }
    if not plans:
        result["remaining"] = 0
        return result

    if mode == "backup":
        backup_dir = _unique_dir(folder / f"{BACKUP_PREFIX}{stamp}")
        for p in plans:
            b = backup_dir / p["rel"]
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p["path"], b)
        for p in plans:
            try:
                written = write_replaced_file(p["path"], p["path"], find, repl)
            except Exception as exc:  # noqa: BLE001
                result["errors"].append({"file": p["rel"], "error": str(exc)})
                continue
            result["modified_files"] += 1
            result["changed_count"] += written
            result["changes"].extend(p["changes"])
            result["per_file"][p["rel"]] = written
        result["backup_dir"] = str(backup_dir)
        rem = search_folder(folder, include_sub, find)
        result["remaining"] = rem["total"]
    else:
        out_dir = _unique_dir(folder.parent / f"{folder.name}_수정본_{stamp}")
        for p in plans:
            dst = out_dir / p["rel"]
            try:
                written = write_replaced_file(p["path"], dst, find, repl)
            except Exception as exc:  # noqa: BLE001
                result["errors"].append({"file": p["rel"], "error": str(exc)})
                continue
            result["modified_files"] += 1
            result["changed_count"] += written
            result["changes"].extend(p["changes"])
            result["per_file"][p["rel"]] = written
        result["output_dir"] = str(out_dir)
        rem = search_folder(out_dir, True, find)
        result["remaining"] = rem["total"]
    return result


# ---------------------------------------------------------------------------
# HTML 렌더링 조각
# ---------------------------------------------------------------------------

def kpi_html(tiles: list[dict]) -> None:
    parts = ['<div class="kpis">']
    for t in tiles:
        sub = f'<small>{esc(t["sub"])}</small>' if t.get("sub") else ""
        parts.append(f'<div class="kpi"><span>{esc(t["label"])}</span><b>{esc(t["value"])}</b>{sub}</div>')
    parts.append("</div>")
    st.html("".join(parts))


def file_table_html(scan: dict) -> str:
    rows = []
    for i, f in enumerate(scan["files"], 1):
        ext = f["ext"]
        err = f'<div class="err-inline">⚠ {esc(f["error"])}</div>' if f.get("error") else ""
        rows.append(
            f'<tr><td class="num">{i}</td>'
            f'<td><span class="ext-pill ext-{ext}">{ext.upper()}</span><span class="fname">{esc(f["file"])}</span>{err}</td>'
            f'<td class="right">{fmt_size(f["size"])}</td>'
            f'<td>{esc(f["summary"])}</td>'
            f'<td class="right">{f["units"]:,}개</td>'
            f'<td class="muted">{esc(f["mtime"])}</td></tr>'
        )
    return ('<table class="fd col-files"><thead><tr><th class="num">#</th><th>파일</th>'
            '<th class="right">크기</th><th>읽힌 구조</th><th class="right">읽은 항목</th><th>수정 시각</th>'
            '</tr></thead><tbody>' + "".join(rows) + "</tbody></table>")


def render_scan(scan: dict) -> None:
    ext_counts = scan.get("ext_counts", {})
    ext_sub = " · ".join(f"{k.upper()} {ext_counts[k]}" for k in EXT_ORDER if ext_counts.get(k))
    kpi_html([
        {"label": "문서 파일", "value": f'{scan["count"]}개', "sub": ext_sub or "지원 형식 없음"},
        {"label": "총 크기", "value": fmt_size(scan["total_size"]), "sub": f'대상 폴더: {display_path(scan["folder"])}'},
        {"label": "읽은 텍스트 항목", "value": f'{scan["total_units"]:,}개', "sub": "문단 · 표 셀 · 시트 셀 · 줄 단위"},
        {"label": "문서 구조", "value": f'표 {scan.get("tables", 0)} · 시트 {scan.get("sheets", 0)}',
         "sub": f'셀 {scan.get("cells", 0):,}개 · 텍스트 {scan.get("lines", 0):,}줄'},
    ])
    if not scan["files"]:
        st.html('<div class="notice blue">폴더에 스캔할 문서(.docx · .xlsx · .txt · .hwpx)가 없습니다.</div>')
        return
    st.html(file_table_html(scan))


def render_search(res: dict) -> None:
    q = res["query"]
    matches = res["matches"]
    if not matches:
        st.html(f'<div class="notice blue"><b>“{esc(q)}”</b> 검색 결과가 없습니다 — {res["files_total"]}개 파일을 모두 확인했습니다.</div>')
        return
    per_ext: dict[str, int] = {}
    per_kind: dict[str, int] = {}
    for m in matches:
        per_ext[m["ext"]] = per_ext.get(m["ext"], 0) + 1
        per_kind[m["kind"]] = per_kind.get(m["kind"], 0) + 1
    ext_sub = " · ".join(f"{k.upper()} {per_ext[k]}건" for k in EXT_ORDER if per_ext.get(k))
    kind_sub = " · ".join(f"{k} {v}건" for k, v in sorted(per_kind.items(), key=lambda x: -x[1]))
    kpi_html([
        {"label": "검색 결과", "value": f'{res["total"]}건', "sub": f'키워드 “{q}”'},
        {"label": "일치 파일", "value": f'{res["files_hit"]} / {res["files_total"]}개', "sub": ext_sub},
        {"label": "위치 유형", "value": f'{len(per_kind)}종', "sub": kind_sub},
    ])
    rows = []
    for i, m in enumerate(matches, 1):
        rows.append(
            f'<tr><td class="num">{i}</td>'
            f'<td><span class="ext-pill ext-{m["ext"]}">{m["ext"].upper()}</span><span class="fname">{esc(m["file"])}</span></td>'
            f'<td><span class="loc">{esc(m["location"])}</span></td>'
            f'<td class="snippet">{snippet_html(m["text"], m["pos"], m["qlen"], radius=26, post_radius=22)}</td></tr>'
        )
    st.html('<table class="fd col-search"><thead><tr><th class="num">#</th><th>파일</th><th>위치</th>'
            '<th>일치 내용 (키워드 강조)</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")
    if res.get("errors"):
        st.html('<div class="notice amber">일부 파일을 읽지 못했습니다: ' + esc(", ".join(e["file"] for e in res["errors"])) + "</div>")


def changes_table_html(changes: list[dict]) -> str:
    rows = []
    for i, ch in enumerate(changes, 1):
        before = snippet_html(ch["text"], ch["pos"], ch["qlen"], radius=16, post_radius=10)
        after = snippet_html(ch["text"], ch["pos"], ch["qlen"], replacement=ch.get("replace", ""),
                             show_old=False, radius=16, post_radius=10)
        rows.append(
            f'<tr><td class="num">{i}</td>'
            f'<td><div><span class="ext-pill ext-{ch["ext"]}">{ch["ext"].upper()}</span><span class="fname">{esc(ch["file"])}</span></div>'
            f'<div class="loc-sub">{esc(ch["location"])}</div></td>'
            f'<td class="snippet">{before}</td><td class="snippet">{after}</td></tr>'
        )
    return ('<table class="fd col-preview"><thead><tr><th class="num">#</th><th>파일 · 위치</th>'
            '<th>변경 전</th><th>변경 후</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")


def render_preview(pv: dict) -> None:
    if pv["total"] == 0:
        st.html(f'<div class="notice blue"><b>바꿀 수 있는 내용이 없습니다.</b> '
                f'‘{esc(pv["find"])}’이(가) {pv["folder"] and display_path(pv["folder"])} 의 문서에 남아 있지 않습니다.</div>')
        return
    chips = "".join(f'<span class="chip">{esc(fn)} <span class="g">{n}건</span></span>' for fn, n in pv["per_file"].items())
    st.html(
        f'<div class="notice amber"><b>미리보기 — 아직 파일에 저장되지 않았습니다.</b> '
        f'‘{esc(pv["find"])}’ → ‘{esc(pv["replace"])}’ · 대상 파일 <b>{pv["modified_files"]}개</b> · 변경 <b>{pv["total"]}건</b>'
        f'<div class="chips">{chips}</div></div>'
    )
    st.html(f'<div class="mini-head">변경될 위치 <span class="cnt">{pv["total"]}건</span></div>')
    st.html(changes_table_html(pv["changes"]))


def render_apply(res: dict) -> None:
    if res["changed_count"] == 0:
        st.html('<div class="notice amber"><b>변경된 내용이 없습니다.</b> 찾을 단어가 대상 문서에 남아 있지 않습니다.</div>')
        return
    if res["mode"] == "backup":
        storage_label = "원본 백업"
        storage_val = Path(res["backup_dir"]).name
        storage_note = (f'원본 백업 위치: <code>{esc(display_path(res["backup_dir"]))}</code>'
                        ' — 문제가 생기면 이 폴더의 파일로 되돌릴 수 있습니다.')
    else:
        storage_label = "출력 폴더"
        storage_val = Path(res["output_dir"]).name
        storage_note = (f'수정본 저장 위치: <code>{esc(display_path(res["output_dir"]))}</code>'
                        ' — 원본 폴더는 그대로 유지됩니다.')
    chips = "".join(f'<span class="chip">{esc(fn)} <span class="g">{n}건</span></span>' for fn, n in res["per_file"].items())
    rem = res["remaining"] if res["remaining"] is not None else "-"
    st.html(
        f'<div class="done"><div class="done-head"><div class="done-icon">✓</div>'
        f'<div><div class="done-title">일괄 수정 완료</div>'
        f'<div class="done-sub">‘{esc(res["find"])}’ → ‘{esc(res["replace"])}’ · 처리 시각 {esc(res["at"])}</div></div></div>'
        f'<div class="done-kpis">'
        f'<div><span>수정 파일</span><b>{res["modified_files"]}개</b></div>'
        f'<div><span>변경 건수</span><b>{res["changed_count"]}건</b></div>'
        f'<div><span>{storage_label}</span><b style="font-size:.92rem;word-break:break-all">{esc(storage_val)}</b></div>'
        f'<div><span>남은 ‘{esc(res["find"])}’</span><b>{rem}건</b></div>'
        f'</div><div class="done-files">{chips}</div>'
        f'<div class="done-note">{storage_note} · 수정 후 자동 재검색으로 남은 검색어를 확인했습니다.</div></div>'
    )
    st.html(f'<div class="mini-head">적용된 변경 내역 <span class="cnt">{res["changed_count"]}건</span></div>')
    st.html(changes_table_html(res["changes"]))


# ---------------------------------------------------------------------------
# Streamlit UI
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(
        page_title="폴더 문서 검색·일괄 수정",
        page_icon="🔍",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.html(f"<style>{CSS}</style>")

    ss = st.session_state
    ss.setdefault("folder_input", str(pick_default_folder()))
    ss.setdefault("include_sub", True)
    ss.setdefault("search_input", DEFAULT_SEARCH)
    ss.setdefault("find_input", DEFAULT_SEARCH)
    ss.setdefault("replace_input", DEFAULT_REPLACE)
    ss.setdefault("save_mode", MODE_BACKUP_LABEL)
    for k in ("scan_result", "search_result", "preview_result", "apply_result", "preview_error", "search_error"):
        ss.setdefault(k, None)

    if ss["scan_result"] is None:
        ss["scan_result"] = scan_folder(resolve_folder(ss["folder_input"]), ss["include_sub"])

    # ---------------- 사이드바 ----------------
    with st.sidebar:
        st.markdown("### 🔍 폴더 문서 도구")
        st.caption("사내 포털·대시보드와 분리된 **독립 실행형 개인 업무 도구**")
        st.text_input("대상 폴더 경로", key="folder_input",
                      help="스캔·검색·수정할 폴더의 경로 (절대 경로 또는 현재 위치 기준 상대 경로)")
        st.checkbox("하위 폴더 포함", key="include_sub")
        if st.button("📂 폴더 스캔", key="btn_scan", type="primary", use_container_width=True):
            folder = resolve_folder(ss["folder_input"])
            ss["scan_result"] = scan_folder(folder, ss["include_sub"])
            ss["search_result"] = None
            ss["preview_result"] = None
            ss["apply_result"] = None
            ss["preview_error"] = None
            ss["search_error"] = None
            st.rerun()

        scan_side = ss["scan_result"]
        if scan_side:
            if scan_side.get("error"):
                st.error(scan_side["error"])
            else:
                st.html(
                    f'<div class="side-stat">📄 스캔된 문서 <b>{scan_side["count"]}개</b> · {fmt_size(scan_side["total_size"])}<br>'
                    f'<span class="muted">최근 스캔 {esc(scan_side["at"])}</span></div>'
                )
        st.divider()
        st.markdown("**지원 형식**")
        st.html('<div class="side-note">DOCX · XLSX · TXT · HWPX<br>숨김 폴더와 <code>_backup_*</code> 폴더는 건너뜁니다.</div>')
        st.markdown("**안전 장치**")
        st.html('<div class="side-note">① 변경될 위치를 먼저 <b>미리보기</b>로 확인<br>'
                '② 실행 시 원본을 <code>_backup_날짜</code> 폴더에 보관하거나 출력 폴더에만 저장<br>'
                '③ 수정 후 남은 검색어를 자동 재검색해 확인</div>')
        st.divider()
        st.html('<div class="side-note">이 도구는 <code>portal_home.py</code> · <code>dashboard.py</code>의 '
                '사이드바 메뉴와 무관한 <b>별도 개인용 도구</b>입니다.</div>')

    # ---------------- 본문 ----------------
    st.html(HERO_HTML)
    scan = ss["scan_result"]

    # 1) 폴더 스캔
    st.html(SECTION1_HTML)
    if scan.get("error"):
        st.html(f'<div class="notice red"><b>폴더를 읽을 수 없습니다.</b> {esc(scan["error"])}</div>')
    else:
        if str(resolve_folder(ss["folder_input"])) != scan.get("folder"):
            st.html('<div class="notice amber">사이드바의 폴더 경로가 바뀌었습니다 — <b>[📂 폴더 스캔]</b>을 눌러 다시 스캔해 주세요.</div>')
        render_scan(scan)

    # 2) 키워드 검색
    st.html(SECTION2_HTML)
    with st.form("search_form", border=False):
        c1, c2 = st.columns([8.6, 2.2], vertical_alignment="bottom")
        with c1:
            st.text_input("찾을 키워드", key="search_input", placeholder="예: 추후 기재, 비제이엠텍")
        with c2:
            search_clicked = st.form_submit_button("🔎 폴더 전체 검색", type="primary", use_container_width=True)

    if search_clicked:
        q = ss["search_input"].strip()
        if not q:
            ss["search_error"] = "찾을 키워드를 입력해 주세요."
            st.rerun()
        folder = resolve_folder(ss["folder_input"])
        ss["scan_result"] = scan_folder(folder, ss["include_sub"])
        ss["search_result"] = search_folder(folder, ss["include_sub"], q)
        ss["preview_result"] = None
        ss["search_error"] = None
        st.rerun()

    if ss.get("search_error"):
        st.html(f'<div class="notice amber">{esc(ss["search_error"])}</div>')
    if ss.get("search_result"):
        render_search(ss["search_result"])
    else:
        st.html('<div class="notice blue">폴더의 모든 문서에서 키워드를 찾아 <b>파일 · 문단 · 표 셀 · 시트 셀 · 줄</b> 위치를 보여 줍니다. '
                '예: <code>추후 기재</code>, <code>비제이엠텍</code></div>')

    # 3) 일괄 수정
    st.html(SECTION3_HTML)
    c1, c2, c3 = st.columns([3.0, 4.0, 3.0], vertical_alignment="bottom")
    with c1:
        st.text_input("찾을 단어", key="find_input", placeholder="예: 추후 기재")
    with c2:
        st.text_input("바꿀 단어", key="replace_input", placeholder="예: 확인 완료 (2026-12-22 점검 예정)")
    with c3:
        st.selectbox("저장 방식", [MODE_BACKUP_LABEL, MODE_OUTPUT_LABEL], key="save_mode")

    find_val = ss["find_input"].strip()
    repl_val = ss["replace_input"]
    cur_folder = str(resolve_folder(ss["folder_input"]))
    pv = ss.get("preview_result")
    pv_match = bool(pv and pv["find"] == find_val and pv["replace"] == repl_val and pv["folder"] == cur_folder)
    can_apply = bool(pv_match and pv["total"] > 0)

    b1, b2, b3 = st.columns([2.1, 2.1, 6.5], vertical_alignment="center")
    with b1:
        preview_clicked = st.button("🔍 변경 미리보기", key="btn_preview", use_container_width=True)
    with b2:
        apply_clicked = st.button("✅ 일괄 수정 실행", key="btn_apply", type="primary",
                                  use_container_width=True, disabled=not can_apply)
    with b3:
        if pv and not pv_match:
            st.html('<div class="hint-inline">입력값 또는 폴더가 바뀌었습니다 — <b>[변경 미리보기]</b>를 다시 실행해 주세요.</div>')
        elif can_apply:
            st.html('<div class="hint-inline ok">미리보기 확인 완료 — <b>[✅ 일괄 수정 실행]</b>을 누르면 저장됩니다.</div>')
        elif ss.get("apply_result") and not pv:
            st.html('<div class="hint-inline ok">수정 완료 — 다른 내용을 바꾸려면 <b>[변경 미리보기]</b>부터 다시 실행하세요.</div>')
        else:
            st.html('<div class="hint-inline">먼저 <b>[변경 미리보기]</b>로 바뀔 위치를 확인하세요. 실행 시 원본은 자동 백업됩니다.</div>')

    if preview_clicked:
        if not find_val:
            ss["preview_error"] = "찾을 단어를 입력해 주세요."
            st.rerun()
        folder = resolve_folder(ss["folder_input"])
        ss["scan_result"] = scan_folder(folder, ss["include_sub"])
        ss["preview_result"] = build_preview(folder, ss["include_sub"], find_val, repl_val)
        ss["preview_error"] = None
        ss["apply_result"] = None
        st.rerun()

    if apply_clicked and can_apply:
        folder = resolve_folder(ss["folder_input"])
        mode = "backup" if ss["save_mode"] == MODE_BACKUP_LABEL else "output"
        res = apply_replace(folder, ss["include_sub"], find_val, repl_val, mode)
        ss["apply_result"] = res
        ss["preview_result"] = None
        ss["scan_result"] = scan_folder(folder, ss["include_sub"])
        q = ss["search_input"].strip()
        ss["search_result"] = search_folder(folder, ss["include_sub"], q) if q else None
        st.rerun()

    if ss.get("preview_error"):
        st.html(f'<div class="notice amber">{esc(ss["preview_error"])}</div>')
    if ss.get("apply_result"):
        render_apply(ss["apply_result"])
    elif ss.get("preview_result"):
        render_preview(ss["preview_result"])


if __name__ == "__main__":
    main()
