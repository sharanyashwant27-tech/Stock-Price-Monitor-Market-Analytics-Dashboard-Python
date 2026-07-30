"""Report export page."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from dashboard.api_client import api_post, show_api_error
from dashboard.ui import hero, inject_styles

inject_styles()
hero("Reports", "Daily / Weekly / Monthly snapshots · Portfolio · Watchlist · Market")

report_type = st.selectbox(
    "Report type",
    ["daily", "weekly", "monthly", "portfolio", "watchlist", "market"],
)
fmt = st.selectbox("Format", ["csv", "excel", "pdf"])

if st.button("Generate report", type="primary"):
    with st.spinner("Generating report..."):
        try:
            result = api_post(
                "/reports/generate",
                json={"report_type": report_type, "format": fmt},
            )
            st.session_state["last_report"] = result
            st.success(f"Generated {result['filename']}")
        except Exception as exc:  # noqa: BLE001
            show_api_error(exc)

report = st.session_state.get("last_report")
if report:
    st.json(
        {
            "filename": report.get("filename"),
            "format": report.get("format"),
            "report_type": report.get("report_type"),
            "size_bytes": report.get("size_bytes"),
            "generated_at": report.get("generated_at"),
        }
    )
    path = Path(report.get("download_path", ""))
    if path.exists():
        mime = {
            "csv": "text/csv",
            "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "pdf": "application/pdf",
        }.get(report.get("format"), "application/octet-stream")
        st.download_button(
            label=f"Download {report['filename']}",
            data=path.read_bytes(),
            file_name=report["filename"],
            mime=mime,
            type="primary",
        )
