"""Local final dashboard entry point: python -m streamlit run main.py."""
from pathlib import Path

import streamlit as st


ROOT = Path(__file__).resolve().parent
HTML = ROOT / "docs/dashboard-prototype.html"
BUNDLE = ROOT / "data/dashboard_handoff/final-analysis/outputs/dashboard_browser_data.js"
SCRIPT_TAG = '<script src="../data/dashboard_handoff/final-analysis/outputs/dashboard_browser_data.js"></script>'


def main():
    st.set_page_config(page_title="Community Notes Explorer", page_icon="📊", layout="wide")
    if not BUNDLE.is_file():
        st.error("The final analysis data is not available in this local workspace.")
        st.info("Place the analysis handoff in data/dashboard_handoff/final-analysis/outputs, "
                "then run: python build_dashboard_browser_data.py")
        return
    html = HTML.read_text(encoding="utf-8")
    if html.count(SCRIPT_TAG) != 1:
        raise ValueError("Final dashboard data script tag is missing or duplicated")
    html = html.replace(SCRIPT_TAG, "<script>" + BUNDLE.read_text(encoding="utf-8") + "</script>")
    st.markdown("<style>.block-container{padding:0;max-width:none}header[data-testid=\"stHeader\"]{display:none}</style>",
                unsafe_allow_html=True)
    st.iframe(html, height="content")


if __name__ == "__main__":
    main()
