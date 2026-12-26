"""The Streamlit app. Run with: streamlit run sampling_design.py"""
import streamlit as st

import advanced_tools
import common_tests
import toolkit
import ui

# Set page configuration
st.set_page_config(
    page_title="Sampling Statistics Explorer",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom styles matching the original Tailwind dashboard
st.markdown("""
    <style>
    .main { background-color: #F8FAFC; }
    div[data-testid="stSidebar"] { background-color: #F1F5F9; }
    h1, h2, h3, h4 { color: #0F172A; font-family: 'Helvetica Neue', Arial, sans-serif; }
    </style>
""", unsafe_allow_html=True)

toolkit.use(ui)
ui.start_report()

# --- NAVIGATION SIDEBAR ---
st.sidebar.markdown(
    '<div style="background: linear-gradient(135deg, #4338CA, #1E1B4B); padding: 20px; margin: -20px -20px 20px -20px; color: white; border-radius: 0 0 12px 12px;">'
    '<h2 style="color: white; margin: 0; font-size: 18px; font-weight: 900;">Sampling Design</h2>'
    '<p style="color: #C7D2FE; margin: 0; font-size: 12px;">Statistical Tools</p>'
    '</div>', 
    unsafe_allow_html=True
)

section = st.sidebar.radio("Section", ["Common tests", "Advanced tools"])
if section == "Common tests":
    pages = common_tests.PAGES
    module = st.sidebar.radio("Select Test", list(pages))
else:
    pages = advanced_tools.CATEGORIES[st.sidebar.selectbox("Select Category", list(advanced_tools.CATEGORIES))]
    module = st.sidebar.radio("Select Tool", list(pages))

st.sidebar.markdown("---")

pages[module]()

# --- REPORT ---
st.sidebar.markdown("### Report")
with st.sidebar.expander("Report details (optional)"):
    project = st.text_input("Project")
    author = st.text_input("Prepared by")
    notes = st.text_area("Notes")
st.sidebar.download_button(
    label="📥 Download report",
    data=ui.build_report(module, project=project, author=author, notes=notes),
    file_name="sampling_report_" + "_".join("".join(c if c.isalnum() else " " for c in module.lower()).split()) + ".html",
    mime="text/html",
    help="Your conclusion, results, charts and inputs, plus the method and assumptions for common tests. Open it in a browser and print it to save a PDF.",
)
