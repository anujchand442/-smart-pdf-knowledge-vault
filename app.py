"""Smart PDF Knowledge Vault — Streamlit web application (Design A: Modern Professional)."""

from datetime import datetime
import html
from typing import Any

import streamlit as st

from src.config import get_settings
from src.db import DatabaseError, DocumentRepository
from src.storage import read_pdf_bytes
from src.vault_service import (
    delete_document_and_file,
    process_and_store_pdf,
    regenerate_document_analysis,
)

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Smart PDF Knowledge Vault",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Complete CSS design system ─────────────────────────────────────────────────
DESIGN_CSS = """
<style>
/* ── Google Font: Inter ─────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

/* ── Global reset ───────────────────────────────────── */
html, body, [class*="css"], .stApp {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}

/* ── App background ─────────────────────────────────── */
.stApp { background: #f1f5f9; }

/* ── Hide default Streamlit chrome ──────────────────── */
#MainMenu, footer, header { visibility: hidden; }

/* ── Sidebar ────────────────────────────────────────── */
[data-testid="stSidebar"] {
    background: #1e293b !important;
    border-right: 1px solid #334155;
}
[data-testid="stSidebar"] * { color: #cbd5e1 !important; }
[data-testid="stSidebarContent"] { padding: 0 !important; }

/* ── Hero header ────────────────────────────────────── */
.hero-header {
    background: linear-gradient(135deg, #1e40af 0%, #2563eb 60%, #3b82f6 100%);
    color: #ffffff;
    padding: 1.6rem 2rem;
    border-radius: 16px;
    margin-bottom: 1.5rem;
    box-shadow: 0 4px 24px rgba(37, 99, 235, 0.18);
    display: flex;
    align-items: center;
    gap: 1rem;
}
.hero-icon { font-size: 2.4rem; line-height: 1; }
.hero-title { margin: 0; font-size: 1.9rem; font-weight: 800; letter-spacing: -0.02em; }
.hero-sub { margin: 0.2rem 0 0 0; font-size: 0.95rem; opacity: 0.85; font-weight: 400; }

/* ── Sidebar brand block ─────────────────────────────── */
.sb-brand {
    padding: 1.4rem 1.2rem 1rem;
    border-bottom: 1px solid #334155;
    margin-bottom: 0.4rem;
}
.sb-brand-title {
    font-size: 1.05rem !important;
    font-weight: 700 !important;
    color: #f1f5f9 !important;
    margin: 0.3rem 0 0.1rem !important;
    display: block;
}
.sb-brand-sub {
    font-size: 0.72rem !important;
    color: #64748b !important;
    display: block;
}

/* ── Sidebar tech stack chips ───────────────────────── */
.sb-stack {
    padding: 0.8rem 1.2rem;
    border-top: 1px solid #334155;
    margin-top: 0.5rem;
}
.sb-stack-label {
    font-size: 0.68rem !important;
    color: #475569 !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    display: block;
    margin-bottom: 0.4rem;
}
.chip {
    display: inline-block;
    background: #334155;
    color: #94a3b8 !important;
    padding: 0.14rem 0.5rem;
    border-radius: 999px;
    font-size: 0.69rem;
    margin: 0.1rem 0.15rem 0.1rem 0;
    font-family: 'Inter', monospace;
}

/* ── Connection dot ─────────────────────────────────── */
.conn-ok  { color: #10b981 !important; font-size: 0.82rem; font-weight: 500; }
.conn-err { color: #ef4444 !important; font-size: 0.82rem; font-weight: 500; }

/* ── Metric cards ───────────────────────────────────── */
.metric-row { display: flex; gap: 1rem; margin-bottom: 1.5rem; flex-wrap: wrap; }
.metric-card {
    background: #ffffff;
    border-radius: 14px;
    padding: 1.2rem 1.4rem;
    flex: 1 1 160px;
    box-shadow: 0 1px 6px rgba(15,23,42,0.07), 0 4px 16px rgba(15,23,42,0.05);
    border: 1px solid #e2e8f0;
    display: flex;
    align-items: center;
    gap: 1rem;
    min-width: 150px;
}
.metric-icon-wrap {
    width: 44px; height: 44px; border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.3rem; flex-shrink: 0;
}
.mi-blue   { background: #dbeafe; }
.mi-indigo { background: #e0e7ff; }
.mi-green  { background: #d1fae5; }
.mi-amber  { background: #fef3c7; }
.metric-num  { font-size: 1.75rem; font-weight: 800; color: #0f172a; line-height: 1.1; }
.metric-label { font-size: 0.75rem; color: #64748b; font-weight: 500; margin-top: 0.1rem; }

/* ── Section header row ──────────────────────────────── */
.section-header {
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 1rem;
}
.section-title {
    font-size: 1.15rem; font-weight: 700; color: #0f172a; margin: 0;
}
.section-sub { font-size: 0.8rem; color: #94a3b8; margin: 0.1rem 0 0 0; }

/* ── Empty vault banner ──────────────────────────────── */
.empty-vault {
    background: #ffffff;
    border: 2px dashed #bfdbfe;
    border-radius: 16px;
    padding: 3rem 2rem;
    text-align: center;
    color: #64748b;
}
.empty-vault .ev-icon { font-size: 3rem; display: block; margin-bottom: 0.6rem; }
.empty-vault .ev-title { font-size: 1.1rem; font-weight: 600; color: #1e293b; }
.empty-vault .ev-sub { font-size: 0.88rem; margin-top: 0.3rem; }

/* ── Document card ───────────────────────────────────── */
.doc-card {
    background: #ffffff;
    border-radius: 14px;
    border: 1px solid #e2e8f0;
    padding: 1.2rem 1.4rem 1rem;
    margin-bottom: 0.9rem;
    box-shadow: 0 1px 4px rgba(15,23,42,0.06), 0 4px 12px rgba(15,23,42,0.04);
    border-top: 3px solid #2563eb;
    transition: box-shadow 0.15s;
}
.doc-card-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 0.8rem; }
.doc-filename {
    font-size: 1.0rem; font-weight: 700; color: #0f172a;
    display: flex; align-items: center; gap: 0.4rem; word-break: break-all;
}
.doc-meta { font-size: 0.78rem; color: #94a3b8; margin-top: 0.3rem; }
.doc-summary { font-size: 0.9rem; color: #475569; margin: 0.7rem 0 0.6rem; line-height: 1.6; }

/* ── Status badges ───────────────────────────────────── */
.badge {
    display: inline-flex; align-items: center; gap: 0.3rem;
    padding: 0.22rem 0.65rem; border-radius: 999px;
    font-size: 0.74rem; font-weight: 600; white-space: nowrap; flex-shrink: 0;
}
.badge-processed { background: #d1fae5; color: #065f46; }
.badge-low_text  { background: #fef3c7; color: #92400e; }
.badge-reviewed  { background: #dbeafe; color: #1e40af; }
.badge-error     { background: #fee2e2; color: #991b1b; }

/* ── Keyword & topic pills ───────────────────────────── */
.pill-topic {
    display: inline-block; background: #dbeafe; color: #1e40af;
    padding: 0.18rem 0.6rem; border-radius: 999px; font-size: 0.75rem;
    font-weight: 600; margin: 0.15rem 0.2rem 0.15rem 0;
}
.pill-kw {
    display: inline-block; background: #f1f5f9; color: #475569;
    border: 1px solid #e2e8f0; padding: 0.16rem 0.55rem;
    border-radius: 999px; font-size: 0.75rem; margin: 0.15rem 0.2rem 0.15rem 0;
}

/* ── Upload guide panel ──────────────────────────────── */
.upload-guide {
    background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 12px;
    padding: 1rem 1.4rem; margin-bottom: 1.2rem;
}
.upload-guide-title { font-size: 0.88rem; font-weight: 600; color: #1e40af; margin-bottom: 0.5rem; }
.upload-step {
    display: flex; align-items: center; gap: 0.6rem;
    font-size: 0.84rem; color: #1e3a8a; margin: 0.3rem 0;
}
.step-num {
    background: #2563eb; color: #fff; border-radius: 50%;
    width: 20px; height: 20px; display: inline-flex;
    align-items: center; justify-content: center; font-size: 0.7rem;
    font-weight: 700; flex-shrink: 0;
}

/* ── Search bar container ────────────────────────────── */
.search-wrap {
    background: #ffffff; border-radius: 14px; border: 1px solid #e2e8f0;
    padding: 1.2rem 1.4rem; margin-bottom: 1.2rem;
    box-shadow: 0 1px 4px rgba(15,23,42,0.06);
}
.search-label { font-size: 0.82rem; font-weight: 600; color: #64748b; margin-bottom: 0.4rem; }
.result-count {
    display: inline-block; background: #2563eb; color: #fff;
    border-radius: 999px; padding: 0.15rem 0.65rem; font-size: 0.78rem;
    font-weight: 700; margin-left: 0.5rem;
}
.no-results {
    background: #fff; border: 2px dashed #e2e8f0; border-radius: 14px;
    padding: 2.5rem; text-align: center; color: #94a3b8;
}
.no-results .nr-icon { font-size: 2.4rem; display: block; margin-bottom: 0.5rem; }
.no-results .nr-title { font-size: 1rem; font-weight: 600; color: #475569; }
.no-results .nr-sub { font-size: 0.84rem; margin-top: 0.3rem; }

/* ── Detail stat chips ───────────────────────────────── */
.stat-chips { display: flex; gap: 0.7rem; flex-wrap: wrap; margin: 0.8rem 0; }
.stat-chip {
    background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px;
    padding: 0.5rem 0.9rem; text-align: center; min-width: 80px;
}
.stat-chip-num  { font-size: 1.3rem; font-weight: 800; color: #0f172a; display: block; }
.stat-chip-lbl  { font-size: 0.7rem; color: #94a3b8; font-weight: 500; display: block; }

/* ── Summary panel ───────────────────────────────────── */
.summary-panel {
    background: #f8fafc; border-left: 4px solid #2563eb; border-radius: 0 12px 12px 0;
    padding: 1rem 1.2rem; font-size: 0.92rem; color: #334155;
    line-height: 1.7; margin: 0.6rem 0;
}

/* ── Danger zone ─────────────────────────────────────── */
.danger-zone {
    background: #fff5f5; border: 1.5px solid #fca5a5; border-radius: 14px;
    padding: 1.2rem 1.4rem; margin-top: 0.5rem;
}
.danger-title { font-size: 0.88rem; font-weight: 700; color: #dc2626; margin-bottom: 0.5rem; }
.danger-warn  { font-size: 0.82rem; color: #7f1d1d; margin-bottom: 0.8rem; }

/* ── About page cards ────────────────────────────────── */
.about-card {
    background: #ffffff; border-radius: 14px; border: 1px solid #e2e8f0;
    padding: 1.4rem; box-shadow: 0 1px 4px rgba(15,23,42,0.06);
    margin-bottom: 1rem;
}
.about-card h3 { font-size: 1rem; font-weight: 700; color: #0f172a; margin: 0 0 0.6rem; }
.about-card p, .about-card li {
    font-size: 0.88rem; color: #475569; line-height: 1.6; margin: 0.2rem 0;
}
.tech-row { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.6rem; }
.tech-chip {
    background: #eff6ff; border: 1px solid #bfdbfe; color: #1e40af;
    border-radius: 8px; padding: 0.3rem 0.7rem; font-size: 0.8rem; font-weight: 600;
}
.feature-check { color: #10b981; margin-right: 0.4rem; }

/* ── Streamlit widget tweaks ─────────────────────────── */
div[data-testid="stMetric"] { display: none; }   /* hide default metrics */
.stButton > button {
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important; border-radius: 8px !important;
}
div[data-testid="stFileUploader"] > div {
    border: 2px dashed #bfdbfe !important;
    border-radius: 12px !important; background: #f8fbff !important;
}
div[data-testid="stForm"] {
    background: #ffffff; border: 1px solid #e2e8f0;
    border-radius: 14px; padding: 1.2rem !important;
}
</style>
"""
st.markdown(DESIGN_CSS, unsafe_allow_html=True)

# ── Navigation options ─────────────────────────────────────────────────────────
NAV_OPTIONS = [
    "🏠 Dashboard",
    "📤 Upload PDFs",
    "📋 My Documents",
    "🔍 Search Knowledge",
    "📄 Document Details",
    "ℹ️ About Project",
]


# ── Utility helpers ────────────────────────────────────────────────────────────
def _fmt_size(b: int) -> str:
    if b < 1024:
        return f"{b} B"
    if b < 1024 * 1024:
        return f"{b/1024:.1f} KB"
    return f"{b/(1024*1024):.2f} MB"


def _fmt_date(v: Any) -> str:
    if isinstance(v, datetime):
        return v.strftime("%d %b %Y")
    return str(v or "—")


def _fmt_datetime(v: Any) -> str:
    if isinstance(v, datetime):
        return v.strftime("%d %b %Y, %H:%M UTC")
    return str(v or "—")


def _badge(status: str) -> str:
    s = status if status in {"processed", "low_text", "reviewed", "error"} else "processed"
    labels = {
        "processed": ("✓", "Processed"),
        "low_text":  ("⚠", "Low Text"),
        "reviewed":  ("★", "Reviewed"),
        "error":     ("✕", "Error"),
    }
    icon, label = labels.get(s, ("·", s.title()))
    return f'<span class="badge badge-{s}">{icon} {label}</span>'


def _pills(items: list[str], css: str, limit: int = 10) -> str:
    if not items:
        return '<span style="color:#94a3b8;font-size:0.82rem;">None</span>'
    return "".join(
        f'<span class="{css}">{html.escape(str(i))}</span>'
        for i in items[:limit]
    )


def _metric_card(icon: str, icon_cls: str, num: Any, label: str) -> str:
    return f"""
    <div class="metric-card">
      <div class="metric-icon-wrap {icon_cls}">{icon}</div>
      <div>
        <div class="metric-num">{num}</div>
        <div class="metric-label">{label}</div>
      </div>
    </div>"""


def _open_doc(doc_id: str) -> None:
    st.session_state["selected_doc_id"] = doc_id
    st.session_state["pending_page"] = "📄 Document Details"
    st.session_state["confirm_delete"] = False


# ── MongoDB connection (cached) ────────────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def _get_repo() -> DocumentRepository:
    return DocumentRepository.from_settings(get_settings())


# ── Document card component ────────────────────────────────────────────────────
def _doc_card(doc: dict[str, Any], key_prefix: str) -> None:
    doc_id   = str(doc["_id"])
    fname    = html.escape(doc.get("file_name") or "Untitled.pdf")
    pages    = doc.get("page_count", 0)
    size     = _fmt_size(int(doc.get("file_size_bytes") or 0))
    date     = _fmt_date(doc.get("upload_date"))
    summary  = doc.get("summary") or "No summary available."
    summary  = summary if len(summary) <= 260 else summary[:257] + "…"
    topics   = doc.get("topics") or []
    keywords = doc.get("keywords") or []
    status   = doc.get("status", "processed")

    card_html = f"""
    <div class="doc-card">
      <div class="doc-card-header">
        <div>
          <div class="doc-filename">📄 {fname}</div>
          <div class="doc-meta">📃 {pages} pages &nbsp;·&nbsp; 💾 {size} &nbsp;·&nbsp; 📅 {date}</div>
        </div>
        {_badge(status)}
      </div>
      <div class="doc-summary">{html.escape(summary)}</div>
      <div>
        <span style="font-size:0.75rem;font-weight:600;color:#64748b;">TOPICS &nbsp;</span>
        {_pills(topics, 'pill-topic', 4)}
        &nbsp;&nbsp;
        <span style="font-size:0.75rem;font-weight:600;color:#64748b;">KEYWORDS &nbsp;</span>
        {_pills(keywords, 'pill-kw', 6)}
      </div>
    </div>"""
    st.markdown(card_html, unsafe_allow_html=True)
    st.button(
        "View Details →",
        key=f"{key_prefix}_{doc_id}",
        on_click=_open_doc,
        args=(doc_id,),
        use_container_width=False,
    )


# ── PAGE: Dashboard ────────────────────────────────────────────────────────────
def _page_dashboard(repo: DocumentRepository) -> None:
    stats = repo.get_stats()

    # Metric row
    cards_html = (
        '<div class="metric-row">'
        + _metric_card("📂", "mi-blue",   stats["total_documents"], "Stored PDFs")
        + _metric_card("📃", "mi-indigo", stats["total_pages"],     "Pages Indexed")
        + _metric_card("✅", "mi-green",  stats["processed_count"], "Processed")
        + _metric_card("⚠️", "mi-amber",  stats["low_text_count"],  "Low Text / Scanned")
        + "</div>"
    )
    st.markdown(cards_html, unsafe_allow_html=True)

    # Recent documents preview (top 5)
    st.markdown(
        '<div class="section-header">'
        '<div><p class="section-title">Recent Documents</p>'
        '<p class="section-sub">Your 5 most recently uploaded PDFs — go to My Documents for the full list.</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    docs = repo.list_documents(limit=5)
    if not docs:
        st.markdown(
            '<div class="empty-vault">'
            '<span class="ev-icon">📭</span>'
            '<div class="ev-title">Your Knowledge Vault is empty</div>'
            '<div class="ev-sub">Upload your first PDF to get started.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        for doc in docs:
            _doc_card(doc, key_prefix="dash")

    col_l, col_r = st.columns([1, 1])
    with col_l:
        if st.button("📤 Upload New PDFs", use_container_width=True, type="primary"):
            st.session_state["pending_page"] = "📤 Upload PDFs"
            st.rerun()
    with col_r:
        if st.button("📋 View All Documents", use_container_width=True):
            st.session_state["pending_page"] = "📋 My Documents"
            st.rerun()


# ── PAGE: Upload PDFs ──────────────────────────────────────────────────────────
def _page_upload(repo: DocumentRepository) -> None:
    settings = get_settings()

    st.markdown(
        '<div class="upload-guide">'
        '<div class="upload-guide-title">📋 How it works</div>'
        '<div class="upload-step"><span class="step-num">1</span>Select one or more PDF files below (up to '
        f'{settings.max_pdf_size_mb} MB each)</div>'
        '<div class="upload-step"><span class="step-num">2</span>Click <strong>Analyze &amp; Save to Vault</strong></div>'
        '<div class="upload-step"><span class="step-num">3</span>Each PDF is validated, extracted, summarized and stored in MongoDB</div>'
        '<div class="upload-step"><span class="step-num">4</span>Duplicate uploads are detected automatically — no re-processing</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    uploaded_files = st.file_uploader(
        "Choose PDF files",
        type=None,
        accept_multiple_files=True,
        label_visibility="collapsed",
        help="PDF files only. Invalid, oversized, empty and password-protected files are safely rejected.",
    )

    if st.button(
        "🚀 Analyze & Save to Vault",
        type="primary",
        disabled=not uploaded_files,
        use_container_width=True,
    ):
        progress = st.progress(0, text="Starting…")
        outcomes = []
        total = len(uploaded_files)

        for idx, f in enumerate(uploaded_files, 1):
            progress.progress((idx - 1) / total, text=f"Processing {f.name} ({idx}/{total})…")
            try:
                outcome = process_and_store_pdf(
                    file_name=f.name,
                    file_bytes=f.getvalue(),
                    repo=repo,
                    settings=settings,
                )
            except DatabaseError as exc:
                st.error(f"Database error saving '{f.name}': {exc}")
                continue
            outcomes.append(outcome)

        progress.progress(1.0, text="Done!")

        for item in outcomes:
            if item.outcome == "created":
                st.success(f"✅ **{item.file_name}** — {item.message}")
            elif item.outcome == "low_text":
                st.warning(f"⚠️ **{item.file_name}** — {item.message}")
            elif item.outcome == "duplicate":
                st.info(f"🔁 **{item.file_name}** — {item.message}")
            else:
                st.error(f"❌ **{item.file_name}** — {item.message}")

        last_ok = next((o for o in reversed(outcomes) if o.document_id), None)
        if last_ok:
            st.button(
                f"Open '{last_ok.file_name}' →",
                on_click=_open_doc,
                args=(last_ok.document_id,),
            )


# ── PAGE: My Documents ─────────────────────────────────────────────────────────
def _page_my_documents(repo: DocumentRepository) -> None:
    docs = repo.list_documents()
    total = len(docs)

    st.markdown(
        f'<div class="section-header">'
        f'<div><p class="section-title">My Documents</p>'
        f'<p class="section-sub">All {total} stored PDF(s), newest first. Summaries load directly from MongoDB.</p></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if not docs:
        st.markdown(
            '<div class="empty-vault">'
            '<span class="ev-icon">📂</span>'
            '<div class="ev-title">No documents yet</div>'
            '<div class="ev-sub">Use <strong>Upload PDFs</strong> to add your first PDF.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        if st.button("📤 Upload PDFs", type="primary"):
            st.session_state["pending_page"] = "📤 Upload PDFs"
            st.rerun()
        return

    for doc in docs:
        _doc_card(doc, key_prefix="mydocs")


# ── PAGE: Search Knowledge ─────────────────────────────────────────────────────
def _page_search(repo: DocumentRepository) -> None:
    topics_list = ["All Topics"] + repo.get_all_topics()

    st.markdown('<div class="search-wrap">', unsafe_allow_html=True)
    col_q, col_t = st.columns([3, 1])
    with col_q:
        query = st.text_input(
            "Search",
            placeholder="🔍  Type keywords, topics, or concepts…",
            label_visibility="collapsed",
        )
    with col_t:
        selected_topic = st.selectbox("Topic", topics_list, label_visibility="collapsed")
    st.markdown("</div>", unsafe_allow_html=True)

    has_query = query.strip() != ""
    has_topic = selected_topic != "All Topics"

    if not has_query and not has_topic:
        # Show recent docs as default state
        st.markdown(
            '<div class="no-results" style="border-style:solid;border-color:#bfdbfe;background:#eff6ff">'
            '<span class="nr-icon">🔍</span>'
            '<div class="nr-title" style="color:#1e40af;">Search your Knowledge Vault</div>'
            '<div class="nr-sub">Type a keyword above or choose a topic to filter your documents.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        recent = repo.list_documents(limit=20)
        if recent:
            st.markdown(
                '<p style="font-size:0.88rem;font-weight:600;color:#64748b;margin:1rem 0 0.5rem;">RECENT DOCUMENTS</p>',
                unsafe_allow_html=True,
            )
            for doc in recent:
                _doc_card(doc, key_prefix="srec")
        return

    results = repo.search_documents(query=query, topic=selected_topic)

    count_label = f'Found <span class="result-count">{len(results)}</span> result(s)'
    if has_query:
        count_label += f' for &nbsp;<strong>"{html.escape(query)}"</strong>'
    if has_topic:
        count_label += f' &nbsp;·&nbsp; topic: <strong>{html.escape(selected_topic)}</strong>'
    st.markdown(
        f'<p style="font-size:0.95rem;color:#0f172a;margin-bottom:0.8rem;">{count_label}</p>',
        unsafe_allow_html=True,
    )

    if not results:
        st.markdown(
            '<div class="no-results">'
            '<span class="nr-icon">🕵️</span>'
            '<div class="nr-title">No matching documents</div>'
            '<div class="nr-sub">Try a broader keyword, check spelling, or select "All Topics".</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    for doc in results:
        _doc_card(doc, key_prefix="shits")


# ── PAGE: Document Details ─────────────────────────────────────────────────────
def _page_details(repo: DocumentRepository) -> None:
    settings = get_settings()
    docs = repo.list_documents()
    if not docs:
        st.info("No documents in the vault yet. Upload a PDF first!")
        return

    doc_map = {str(d["_id"]): d for d in docs}
    sel_id  = st.session_state.get("selected_doc_id")
    if sel_id not in doc_map:
        sel_id = str(docs[0]["_id"])
        st.session_state["selected_doc_id"] = sel_id

    chosen_id = st.selectbox(
        "Select document",
        options=list(doc_map.keys()),
        index=list(doc_map.keys()).index(sel_id),
        format_func=lambda did: f"{doc_map[did].get('file_name')} — {doc_map[did].get('page_count',0)} pages",
        label_visibility="collapsed",
    )
    st.session_state["selected_doc_id"] = chosen_id

    doc = repo.get_document(chosen_id)
    if not doc:
        st.error("Document not found — it may have been deleted.")
        return

    # ── Title row
    fname  = html.escape(doc.get("file_name") or "Untitled.pdf")
    status = doc.get("status", "processed")
    st.markdown(
        f'<h2 style="font-size:1.5rem;font-weight:800;color:#0f172a;margin:0.5rem 0 0.3rem;">📄 {fname}</h2>'
        f'{_badge(status)}',
        unsafe_allow_html=True,
    )

    # ── Stat chips
    chips_html = (
        '<div class="stat-chips">'
        f'<div class="stat-chip"><span class="stat-chip-num">{doc.get("page_count",0)}</span><span class="stat-chip-lbl">Pages</span></div>'
        f'<div class="stat-chip"><span class="stat-chip-num">{doc.get("word_count",0):,}</span><span class="stat-chip-lbl">Words</span></div>'
        f'<div class="stat-chip"><span class="stat-chip-num">{_fmt_size(int(doc.get("file_size_bytes") or 0))}</span><span class="stat-chip-lbl">File Size</span></div>'
        f'<div class="stat-chip"><span class="stat-chip-num">{_fmt_date(doc.get("upload_date"))}</span><span class="stat-chip-lbl">Uploaded</span></div>'
        '</div>'
    )
    st.markdown(chips_html, unsafe_allow_html=True)
    st.caption(f"Last analyzed: {_fmt_datetime(doc.get('last_analyzed_at'))}")

    # ── Action buttons
    btn_col1, btn_col2, btn_col3 = st.columns([2, 2, 1])
    with btn_col1:
        try:
            pdf_bytes = read_pdf_bytes(doc.get("file_path", ""), settings.upload_dir)
            st.download_button(
                label="⬇️ Download / Open PDF",
                data=pdf_bytes,
                file_name=doc.get("file_name", "document.pdf"),
                mime="application/pdf",
                use_container_width=True,
            )
        except (FileNotFoundError, ValueError):
            st.warning("Original PDF file missing from local storage.")
    with btn_col2:
        if st.button("🔄 Regenerate Analysis", use_container_width=True):
            updated = regenerate_document_analysis(chosen_id, repo)
            if updated:
                st.success("Analysis regenerated and saved to MongoDB!")
                st.rerun()
            else:
                st.error("Could not regenerate analysis.")

    st.divider()

    # ── Summary
    summary_text = html.escape(doc.get("summary") or "No summary available.")
    st.markdown(
        f'<p style="font-size:0.9rem;font-weight:700;color:#0f172a;margin-bottom:0.3rem;">📝 Summary</p>'
        f'<div class="summary-panel">{summary_text}</div>',
        unsafe_allow_html=True,
    )

    # ── Keywords & Topics
    kw_col, tp_col = st.columns(2)
    with kw_col:
        st.markdown(
            '<p style="font-size:0.9rem;font-weight:700;color:#0f172a;margin:0.8rem 0 0.3rem;">🏷️ Keywords</p>'
            + _pills(doc.get("keywords") or [], "pill-kw", 20),
            unsafe_allow_html=True,
        )
    with tp_col:
        st.markdown(
            '<p style="font-size:0.9rem;font-weight:700;color:#0f172a;margin:0.8rem 0 0.3rem;">📂 Topics</p>'
            + _pills(doc.get("topics") or [], "pill-topic", 10),
            unsafe_allow_html=True,
        )

    # ── Notes
    if doc.get("notes"):
        st.info(f"📌 **Notes:** {doc['notes']}")

    # ── PDF metadata & extracted text (collapsed)
    if doc.get("pdf_metadata"):
        with st.expander("📋 PDF File Metadata"):
            st.json(doc["pdf_metadata"])

    with st.expander("📃 View Extracted Text"):
        extracted = doc.get("extracted_text") or ""
        if extracted:
            st.text_area("text", value=extracted, height=250, disabled=True, label_visibility="collapsed")
        else:
            st.info("No extractable text was stored (blank or scanned PDF).")

    st.divider()

    # ── Edit form
    with st.expander("✏️ Edit Analysis & Metadata"):
        with st.form(key=f"edit_{chosen_id}"):
            new_summary = st.text_area("Summary", value=doc.get("summary") or "", height=120)
            new_kw_str  = st.text_input("Keywords (comma-separated)", value=", ".join(doc.get("keywords") or []))
            new_tp_str  = st.text_input("Topics (comma-separated)",   value=", ".join(doc.get("topics") or []))
            choices     = ["processed", "reviewed", "low_text"]
            cur_status  = doc.get("status", "processed")
            status_idx  = choices.index(cur_status) if cur_status in choices else 0
            new_status  = st.selectbox("Status", choices, index=status_idx)
            new_notes   = st.text_area("Personal Notes", value=doc.get("notes") or "", height=70)

            if st.form_submit_button("💾 Save Changes", type="primary"):
                updates = {
                    "summary":  new_summary.strip(),
                    "keywords": [k.strip() for k in new_kw_str.split(",") if k.strip()],
                    "topics":   [t.strip() for t in new_tp_str.split(",") if t.strip()],
                    "status":   new_status,
                    "notes":    new_notes.strip(),
                }
                if repo.update_document(chosen_id, updates):
                    st.success("Changes saved to MongoDB!")
                    st.rerun()
                else:
                    st.error("Failed to save updates.")

    # ── Danger zone
    st.markdown(
        '<div class="danger-zone">'
        '<div class="danger-title">🗑️ Danger Zone</div>'
        '<div class="danger-warn">This action permanently removes the document record from MongoDB '
        'and deletes the stored PDF file from local storage. It cannot be undone.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    confirm = st.checkbox(
        "I understand this is permanent and cannot be undone.",
        key="confirm_delete",
    )
    if st.button("Delete Permanently", type="secondary", disabled=not confirm):
        if delete_document_and_file(chosen_id, repo, settings):
            st.session_state["selected_doc_id"] = None
            st.session_state["pending_page"] = "🏠 Dashboard"
            st.success("Document deleted successfully.")
            st.rerun()
        else:
            st.error("Could not delete this document.")


# ── PAGE: About Project ────────────────────────────────────────────────────────
def _page_about() -> None:
    st.markdown(
        '<div class="about-card">'
        '<h3>📚 Smart PDF Knowledge Vault</h3>'
        '<p>A NoSQL mini-project built with Python, Streamlit, PyMuPDF and MongoDB Atlas. '
        'It converts static PDF files into a structured, reusable, and searchable knowledge library. '
        'Users upload PDFs which are automatically analyzed and stored — summaries, keywords and topics '
        'are retrieved instantly from MongoDB without re-reading the original file.</p>'
        '<div class="tech-row">'
        '<span class="tech-chip">Python 3.14</span>'
        '<span class="tech-chip">Streamlit</span>'
        '<span class="tech-chip">PyMuPDF</span>'
        '<span class="tech-chip">MongoDB Atlas</span>'
        '<span class="tech-chip">PyMongo</span>'
        '<span class="tech-chip">Free NLP</span>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            '<div class="about-card"><h3>✨ Core Features</h3><ul>'
            '<li><span class="feature-check">✓</span>Multi-PDF upload with validation</li>'
            '<li><span class="feature-check">✓</span>Automatic text extraction (PyMuPDF)</li>'
            '<li><span class="feature-check">✓</span>Free offline NLP — summary, keywords, topics</li>'
            '<li><span class="feature-check">✓</span>Duplicate detection via SHA-256 file hash</li>'
            '<li><span class="feature-check">✓</span>Full-text search across entire collection</li>'
            '<li><span class="feature-check">✓</span>CRUD — Create, Read, Update, Delete</li>'
            '<li><span class="feature-check">✓</span>Regenerate analysis without re-uploading</li>'
            '<li><span class="feature-check">✓</span>Download original PDF from the vault</li>'
            '<li><span class="feature-check">✓</span>Graceful handling of blank / scanned PDFs</li>'
            '</ul></div>',
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            '<div class="about-card"><h3>🗄️ MongoDB Schema</h3>'
            '<p>Each document in the <code>documents</code> collection stores:</p><ul>'
            '<li><code>file_name</code> — Original PDF filename</li>'
            '<li><code>file_path</code> — Local storage reference</li>'
            '<li><code>file_hash</code> — SHA-256 for duplicate detection</li>'
            '<li><code>page_count</code>, <code>word_count</code>, <code>char_count</code></li>'
            '<li><code>extracted_text</code> — Full text from PyMuPDF</li>'
            '<li><code>summary</code> — Auto-generated concise summary</li>'
            '<li><code>keywords</code> — Top ranked terms (array)</li>'
            '<li><code>topics</code> — Classified subject areas (array)</li>'
            '<li><code>status</code> — processed / low_text / reviewed</li>'
            '<li><code>upload_date</code>, <code>last_analyzed_at</code></li>'
            '</ul></div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="about-card"><h3>🔍 MongoDB Indexes</h3>'
        '<p>Five indexes are created automatically on first connection to ensure fast queries:</p>'
        '<div class="tech-row">'
        '<span class="tech-chip">Text Search Index</span>'
        '<span class="tech-chip">Upload Date ↓</span>'
        '<span class="tech-chip">Keywords Array</span>'
        '<span class="tech-chip">Topics Array</span>'
        '<span class="tech-chip">File Hash (Unique)</span>'
        '</div>'
        '<p style="margin-top:0.6rem;">The text index covers <code>file_name</code>, <code>summary</code>, '
        '<code>keywords</code>, <code>topics</code> and <code>extracted_text</code> for instant '
        'cross-collection search.</p>'
        '</div>',
        unsafe_allow_html=True,
    )


# ── Main application entry point ───────────────────────────────────────────────
def main() -> None:

    # Apply pending navigation from button callbacks
    if "pending_page" in st.session_state:
        st.session_state["active_page"] = st.session_state.pop("pending_page")
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = NAV_OPTIONS[0]

    # ── Sidebar ──────────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown(
            '<div class="sb-brand">'
            '<span style="font-size:1.9rem;">📚</span>'
            '<span class="sb-brand-title">PDF Knowledge Vault</span>'
            '<span class="sb-brand-sub">Smart Document Intelligence</span>'
            '</div>',
            unsafe_allow_html=True,
        )

        selected_page = st.radio(
            "nav",
            NAV_OPTIONS,
            key="active_page",
            label_visibility="collapsed",
        )

    # ── Try to connect to MongoDB ─────────────────────────────────────────────
    try:
        repo = _get_repo()
        with st.sidebar:
            st.markdown('<p class="conn-ok">● MongoDB Atlas: Connected</p>', unsafe_allow_html=True)
    except DatabaseError as exc:
        with st.sidebar:
            st.markdown('<p class="conn-err">● MongoDB Atlas: Disconnected</p>', unsafe_allow_html=True)
        st.error(f"**Database Connection Error:** {exc}")
        st.info("Check `MONGODB_URI` in your `.env` file, your internet connection, and MongoDB Atlas Network Access settings.")
        if st.button("🔄 Retry Connection"):
            _get_repo.clear()
            st.rerun()
        return

    # ── Sidebar tech stack ────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown(
            '<div class="sb-stack">'
            '<span class="sb-stack-label">Tech Stack</span>'
            '<span class="chip">Python 3.14</span>'
            '<span class="chip">Streamlit</span>'
            '<span class="chip">PyMuPDF</span>'
            '<span class="chip">MongoDB Atlas</span>'
            '<span class="chip">PyMongo</span>'
            '</div>',
            unsafe_allow_html=True,
        )

    # ── Hero header ───────────────────────────────────────────────────────────
    page_subtitles = {
        "🏠 Dashboard":        "Overview of your knowledge vault",
        "📤 Upload PDFs":      "Add new PDFs to your vault",
        "📋 My Documents":     "Browse your complete document collection",
        "🔍 Search Knowledge": "Search across summaries, keywords and topics",
        "📄 Document Details": "View, edit, or delete a document",
        "ℹ️ About Project":    "Project overview, schema, and technology",
    }
    subtitle = page_subtitles.get(selected_page, "")
    st.markdown(
        f'<div class="hero-header">'
        f'<div class="hero-icon">📚</div>'
        f'<div>'
        f'<p class="hero-title">Smart PDF Knowledge Vault</p>'
        f'<p class="hero-sub">{subtitle}</p>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Route to page ─────────────────────────────────────────────────────────
    if selected_page == "🏠 Dashboard":
        _page_dashboard(repo)
    elif selected_page == "📤 Upload PDFs":
        _page_upload(repo)
    elif selected_page == "📋 My Documents":
        _page_my_documents(repo)
    elif selected_page == "🔍 Search Knowledge":
        _page_search(repo)
    elif selected_page == "📄 Document Details":
        _page_details(repo)
    elif selected_page == "ℹ️ About Project":
        _page_about()


if __name__ == "__main__":
    main()
