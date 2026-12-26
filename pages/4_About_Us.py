"""CarbonLens — About Us (placeholder)."""

import streamlit as st

from ui_common import inject_global_styles, render_navbar


st.set_page_config(
    page_title="CarbonLens – About Us",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_global_styles(hide_sidebar=True)
render_navbar(active="About Us")

st.title("About Us")
st.info("This page is coming soon. Content will be added here.")

# why we do it, do story telling