"""Streamlit web UI for AI SOC Analyst (RAG-Based)."""

from __future__ import annotations

import html
import logging
import re
import sys
from pathlib import Path
from typing import Any, Protocol

import streamlit as st

# Ensure project root is on sys.path when launched via `streamlit run app.py`.
_APP_ROOT = Path(__file__).resolve().parent
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from src.config import load_config, resolve_config_path  # noqa: E402
from src.ingest.chunker import build_chunks  # noqa: E402
from src.llm.llm_client import LLMClient  # noqa: E402
from src.models import TriageResult  # noqa: E402
from src.rag.retriever import Retriever  # noqa: E402
from src.rag.vector_store import (  # noqa: E402
    LocalVectorStore,
    build_and_save_vectorstore,
)
from src.triage.analyst import SOCAnalyst  # noqa: E402

logger = logging.getLogger(__name__)


class UploadedTextFile(Protocol):
    """Minimal interface needed to read a Streamlit uploaded text file."""

    name: str

    def getvalue(self) -> bytes:
        """Return the complete uploaded file contents."""


SEVERITY_COLORS = {
    "Critical": "#ff4d6d",
    "High": "#ff9f1c",
    "Medium": "#38bdf8",
    "Low": "#22c55e",
}


def inject_custom_css() -> None:
    """Apply a modern dark SOC-themed gradient background with glassmorphism cards."""
    st.markdown(
        """
        <style>
        /* Main app background: deep midnight navy with subtle cyan & indigo radial glows */
        .stApp {
            background:
                radial-gradient(circle at 12% 18%, rgba(56, 189, 248, 0.16), transparent 34%),
                radial-gradient(circle at 88% 12%, rgba(99, 102, 241, 0.20), transparent 36%),
                radial-gradient(circle at 50% 92%, rgba(16, 185, 129, 0.12), transparent 38%),
                linear-gradient(135deg, #050816 0%, #0b1120 48%, #0f172a 100%);
            color: #e2e8f0;
        }

        /* Sidebar glass styling */
        section[data-testid="stSidebar"] {
            background: rgba(15, 23, 42, 0.78);
            backdrop-filter: blur(14px);
            border-right: 1px solid rgba(148, 163, 184, 0.18);
        }

        /* Header title banner */
        .soc-hero {
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.85), rgba(30, 41, 59, 0.65));
            border: 1px solid rgba(56, 189, 248, 0.28);
            border-radius: 18px;
            padding: 1.4rem 1.8rem;
            margin-bottom: 1.2rem;
            box-shadow: 0 12px 35px rgba(2, 6, 23, 0.55);
            backdrop-filter: blur(12px);
        }
        .soc-hero h1 {
            margin: 0;
            font-size: 2.15rem;
            font-weight: 800;
            background: linear-gradient(90deg, #e0f2fe 0%, #38bdf8 45%, #818cf8 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            letter-spacing: 0.3px;
        }
        .soc-hero p {
            margin: 0.45rem 0 0 0;
            color: #cbd5e1;
            font-size: 0.98rem;
        }

        /* Severity pill badge */
        .sev-badge {
            display: inline-block;
            padding: 0.3rem 0.9rem;
            border-radius: 999px;
            font-weight: 700;
            font-size: 0.92rem;
            letter-spacing: 0.4px;
            margin-bottom: 0.4rem;
        }

        /* Subtle glass containers & expanders */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: rgba(15, 23, 42, 0.62);
            border: 1px solid rgba(148, 163, 184, 0.20) !important;
            border-radius: 14px;
            backdrop-filter: blur(10px);
        }
        div[data-testid="stExpander"] {
            background: rgba(15, 23, 42, 0.55);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 12px;
        }

        /* Text areas & inputs */
        .stTextArea textarea, .stTextInput input {
            background-color: rgba(15, 23, 42, 0.85) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(56, 189, 248, 0.30) !important;
            border-radius: 10px !important;
        }

        /* Primary buttons */
        .stButton > button[kind="primary"] {
            background: linear-gradient(90deg, #0284c7 0%, #4f46e5 100%);
            border: none;
            border-radius: 10px;
            font-weight: 600;
            box-shadow: 0 6px 20px rgba(56, 189, 248, 0.25);
        }
        .stButton > button[kind="primary"]:hover {
            filter: brightness(1.1);
            transform: translateY(-1px);
        }

        /* Tabs styling */
        button[data-baseweb="tab"] {
            color: #cbd5e1;
            font-weight: 600;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #38bdf8;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


SLA = {
    "Critical": "15 मिनट के अंदर",
    "High": "1 घंटे के अंदर",
    "Medium": "आज ही जाँच करें",
    "Low": "सिर्फ़ log में रखें",
}


def inject_premium_css() -> None:
    """Animated aurora + cyber grid background and response cards."""
    st.markdown(
        """<style>
.stApp {background:
 linear-gradient(rgba(56,189,248,.05) 1px, transparent 1px) 0 0/44px 44px,
 linear-gradient(90deg, rgba(56,189,248,.05) 1px, transparent 1px) 0 0/44px 44px,
 linear-gradient(125deg,#020617,#0c1445,#2e1065,#042f2e,#020617) 0 0/400% 400%;
 animation: aurora 18s ease infinite;}
@keyframes aurora {0%{background-position:0 0,0 0,0% 50%}50%{background-position:0 0,0 0,100% 50%}100%{background-position:0 0,0 0,0% 50%}}
header[data-testid="stHeader"]{background:transparent}
.soc-hero{box-shadow:0 0 40px rgba(129,140,248,.35)}
.card{background:rgba(15,23,42,.72);border:1px solid rgba(148,163,184,.22);border-left:4px solid var(--c);border-radius:14px;padding:1rem 1.2rem;margin:.55rem 0;backdrop-filter:blur(12px);box-shadow:0 10px 30px rgba(0,0,0,.35);transition:transform .2s}
.card:hover{transform:translateY(-3px)}
.card h4{color:var(--c);margin:0 0 .4rem 0;font-size:.95rem;letter-spacing:.5px}
.card p,.card li{color:#e2e8f0;line-height:1.6;margin:.15rem 0}
@media (prefers-reduced-motion: reduce){.stApp{animation:none}}
</style>""",
        unsafe_allow_html=True,
    )


def card(title: str, value: str, color: str, as_list: bool = True) -> None:
    """Draw one response card. `value` is already HTML-escaped."""
    text = html.unescape(value)
    parts = [p.strip() for p in re.split(r"(?<=[.!?;])\s+", text) if p.strip()]
    if as_list and parts:
        body = "<ul>" + "".join(f"<li>{html.escape(p)}</li>" for p in parts) + "</ul>"
    else:
        body = f"<p>{html.escape(text)}</p>"
    st.markdown(
        f'<div class="card" style="--c:{color}"><h4>{title}</h4>{body}</div>',
        unsafe_allow_html=True,
    )


def ensure_vector_store(
    config: dict[str, Any],
    force_rebuild: bool = False,
) -> LocalVectorStore:
    """Load a complete local index or rebuild it from the configured playbook."""
    pdf_path = resolve_config_path(
        config,
        "pdf_path",
        "data/raw/AI SOC Analyst Fake Alerts.pdf",
    )
    chunks_path = resolve_config_path(config, "chunks_path", "data/chunks/chunks.json")
    vectorstore_dir = resolve_config_path(config, "vectorstore_dir", "vectorstore")

    store = LocalVectorStore(store_dir=vectorstore_dir)
    if force_rebuild or not chunks_path.exists() or not store.exists():
        build_chunks(pdf_path=pdf_path, output_path=chunks_path)
        store = build_and_save_vectorstore(
            chunks_path=chunks_path, store_dir=vectorstore_dir
        )
    else:
        store.load()
    return store


_LOG_START_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}")


def parse_log_entries(text: str) -> list[str]:
    """Split text into individual log entries, keeping wrapped continuation lines together."""
    entries: list[str] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        has_time = bool(_LOG_START_RE.match(stripped))
        continued = bool(entries) and (
            entries[-1].endswith("|") or stripped.startswith("|")
        )
        if not entries or has_time or ("event=" in stripped.lower() and not continued):
            entries.append(stripped)
        else:
            entries[-1] = f"{entries[-1]} {stripped}"
    return entries


def parse_uploaded_txt(uploaded_file: UploadedTextFile) -> list[str]:
    """Read individual log entries from an uploaded .txt file."""
    try:
        content = uploaded_file.getvalue().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(
            f"Uploaded file {uploaded_file.name} is not valid UTF-8 text."
        ) from exc
    return parse_log_entries(content)


def parse_five_fields(response_text: str) -> dict[str, str]:
    """Extract the 5 structured triage fields from the LLM / fallback response."""
    cleaned = re.sub(
        r"\n?\[Note:.*?\]\s*$",
        "",
        response_text.strip(),
        flags=re.DOTALL | re.IGNORECASE,
    )
    # Strip optional markdown bolding around field labels (e.g. **Severity:**)
    cleaned = re.sub(
        r"\*\*(Severity|Analysis|Recommended Response|Do|Don[’']t):?\*\*:?",
        r"\1:",
        cleaned,
        flags=re.IGNORECASE,
    )
    labels = ["Severity", "Analysis", "Recommended Response", "Do", "Don't"]
    parsed: dict[str, str] = {}
    for label in labels:
        pattern = (
            rf"{re.escape(label)}:\s*(.+?)"
            r"(?=\n(?:Severity|Analysis|Recommended Response|Do|Don[’']t):|\Z)"
        )
        match = re.search(pattern, cleaned, re.DOTALL | re.IGNORECASE)
        if match:
            parsed[label] = " ".join(match.group(1).strip().splitlines()).strip()
    return parsed


def _matched_alert_label(result: TriageResult) -> str:
    ret = result["retrieval"]
    if ret["status"] == "no match" or not ret["results"]:
        return "No matching playbook (Manual review)"
    for item in ret["results"]:
        chunk = item["chunk"]
        if chunk["metadata"].get("severity") in ("Critical", "High", "Medium", "Low"):
            return chunk["metadata"].get("alert_type", chunk["heading"])
    return ret["results"][0]["chunk"]["metadata"].get("alert_type", "Reference")


def render_triage_result(result: TriageResult, key_prefix: str = "single") -> None:
    """Render one triage result without changing its response fields."""
    severity = result["severity"]
    color = SEVERITY_COLORS.get(severity, "#94a3b8")
    ret = result["retrieval"]
    alert_label = html.escape(_matched_alert_label(result))
    fields = {
        k: html.escape(v) for k, v in parse_five_fields(result["response"]).items()
    }

    st.markdown(
        f'<div style="display:flex; align-items:center; gap:0.75rem; flex-wrap:wrap; margin-bottom:0.35rem;">'
        f'<span class="sev-badge" style="background:{color}22; color:{color}; border:1px solid {color}66; margin:0;">'
        f"Severity: {html.escape(severity)}</span>"
        f'<span style="color:#e2e8f0; font-weight:700; font-size:1.05rem;">{alert_label}</span>'
        f"</div>",
        unsafe_allow_html=True,
    )
    st.caption(
        f"Match Status: `{ret['status']}`  •  "
        f"Best Score: `{ret['best_score']}`  •  "
        f"Threshold: `{ret['threshold']}`"
    )

    st.markdown("**Log Line:**")
    st.code(result["log"], language="text")

    if fields:
        card(
            "⏱️ Priority & Responsibility",
            f"Owner: SOC Analyst. Action समय: {SLA.get(severity, 'Manual review')}.",
            color,
        )
        card("🔎 Analysis", fields.get("Analysis", "—"), "#38bdf8", as_list=False)
        card(
            "🛠️ Recommended Response",
            fields.get("Recommended Response", "—"),
            "#a5b4fc",
        )
        col_do, col_dont = st.columns(2)
        with col_do:
            card("✅ Do", fields.get("Do", "—"), "#4ade80")
        with col_dont:
            card("⛔ Don't", fields.get("Don't", "—"), "#fb7185")
        st.download_button(
            "📥 Incident report",
            data=f"Log: {result['log']}\n\n{result['response']}",
            file_name="incident_report.txt",
            key=f"{key_prefix}_report",
        )
    else:
        st.text_area(
            "5-Field Triage Output",
            value=result["response"],
            height=195,
            disabled=True,
            key=f"{key_prefix}_response",
        )


def main() -> None:
    """Run the Streamlit dashboard."""
    st.set_page_config(
        page_title="AI SOC Analyst",
        page_icon="🛡️",
        layout="wide",
    )
    inject_custom_css()
    inject_premium_css()

    try:
        config = load_config()
        pdf_path = resolve_config_path(
            config,
            "pdf_path",
            "data/raw/AI SOC Analyst Fake Alerts.pdf",
        )
        new_logs_path = resolve_config_path(config, "new_logs_path", "new_logs.txt")
    except (OSError, ValueError) as exc:
        logger.exception("Unable to load project configuration.")
        st.error(f"Unable to initialize the application: {exc}")
        st.stop()

    st.markdown(
        """
        <div class="soc-hero">
            <h1>🛡️ AI SOC Analyst</h1>
            <p>RAG-powered security log triage using built-in PDF alert playbooks and TXT logs — or upload your own TXT query file.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Sidebar: Built-in Files
    with st.sidebar:
        st.subheader("📁 Built-in Files")
        if pdf_path.exists():
            st.download_button(
                label=f"📄 {pdf_path.name}",
                data=pdf_path.read_bytes(),
                file_name=pdf_path.name,
                mime="application/pdf",
                use_container_width=True,
            )
        if new_logs_path.exists():
            st.download_button(
                label=f"📝 {new_logs_path.name}",
                data=new_logs_path.read_bytes(),
                file_name=new_logs_path.name,
                mime="text/plain",
                use_container_width=True,
            )

    try:
        llm_client = LLMClient()
        store = ensure_vector_store(config)
        retriever = Retriever(vector_store=store)
        analyst = SOCAnalyst(retriever=retriever, llm_client=llm_client)
    except (OSError, ValueError, RuntimeError) as exc:
        logger.exception("Unable to initialize triage services.")
        st.error(f"Unable to initialize triage services: {exc}")
        st.stop()

    st.subheader("🔍 Log Triage (Text / TXT Upload)")
    col_left, col_right = st.columns([1.2, 1])

    with col_left:
        sample_log = (
            "2026-12-21 14:30:05 | host=LAPTOP-HR-07 | user=priya.nair | "
            "event=OUTBOUND_TRANSFER | dest_ip=91.214.124.10 | dest_country=Unknown | "
            "size=2.4GB | protocol=HTTPS"
        )
        log_input = st.text_area(
            "Paste a single security log line (or multiple lines):",
            value=sample_log,
            height=130,
        )

    with col_right:
        uploaded_txt = st.file_uploader(
            "Or upload your own .txt log file:",
            type=["txt"],
            help="Each non-empty line in the uploaded TXT file will be analyzed.",
        )
        uploaded_lines: list[str] | None = None
        if uploaded_txt is not None:
            try:
                uploaded_lines = parse_uploaded_txt(uploaded_txt)
            except ValueError as exc:
                logger.warning("Rejected uploaded text file: %s", exc)
                st.error(str(exc))
            else:
                st.success(
                    f"Loaded **{len(uploaded_lines)}** log line(s) from `{uploaded_txt.name}`."
                )

    if st.button("🚀 Analyze", type="primary"):
        target_logs: list[str] = []
        if uploaded_txt is not None:
            target_logs = uploaded_lines or []
        elif log_input.strip():
            target_logs = parse_log_entries(log_input)

        if not target_logs:
            if uploaded_txt is None or uploaded_lines is not None:
                st.warning("Please enter a log line or upload a non-empty .txt file.")
            st.session_state.pop("triage_results", None)
        else:
            with st.spinner(f"Analyzing {len(target_logs)} log(s)..."):
                done: list[TriageResult] = []
                for line in target_logs:
                    try:
                        done.append(analyst.triage_log(line))
                    except (OSError, ValueError, RuntimeError, KeyError) as exc:
                        logger.exception("Unable to triage a log entry.")
                        st.error(f"Log analyze नहीं हुआ: {exc}")
                st.session_state["triage_results"] = done

    results: list[TriageResult] = st.session_state.get("triage_results", [])
    if results:
        st.divider()
        if len(results) == 1:
            with st.container(border=True):
                render_triage_result(results[0], key_prefix="single_0")
        else:
            summary_rows = [
                {
                    "Log #": idx,
                    "User": res["parsed"].get("user") or "—",
                    "Event": res["parsed"].get("event") or "—",
                    "Matched Alert": _matched_alert_label(res),
                    "Severity": res["severity"],
                    "Score": res["retrieval"]["best_score"],
                }
                for idx, res in enumerate(results, start=1)
            ]
            st.markdown(f"#### 📊 Summary ({len(results)} logs analyzed)")
            st.dataframe(summary_rows, hide_index=True, use_container_width=True)

            options = [
                f"Log #{idx} — {row['Severity']} | {row['Matched Alert']} ({row['Event']})"
                for idx, row in enumerate(summary_rows, start=1)
            ]
            selected_idx = st.selectbox(
                "Select a log to view its specific recommendation:",
                options=range(len(results)),
                format_func=lambda i: options[i],
                key="selected_log_idx",
            )
            with st.container(border=True):
                render_triage_result(
                    results[selected_idx], key_prefix=f"selected_{selected_idx}"
                )


if __name__ == "__main__":
    main()
