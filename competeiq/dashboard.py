from __future__ import annotations

import streamlit as st

from competeiq.data_loader import dataset_exists


def run_dashboard() -> None:
    st.set_page_config(
        page_title="CompeteIQ",
        page_icon="🧳",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.title("CompeteIQ")
    st.caption("Amazon India luggage intelligence dashboard")

    if not dataset_exists():
        st.warning(
            "Dataset not found yet. Run `python scripts/build_dataset.py` to generate the cleaned dataset."
        )
        st.stop()

    st.info("Dashboard scaffolding is ready. Analytics views are being wired next.")
