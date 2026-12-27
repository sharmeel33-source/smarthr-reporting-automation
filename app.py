"""SmartHR: upload a monthly HR file, get cleaned data, KPIs, a dashboard and reports.

Run:  streamlit run app.py
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "dashboard")]

import cleaning  # noqa: E402
import kpis  # noqa: E402
import views  # noqa: E402
from loader import UploadError, read_tables  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("app")

SAMPLES = {"Clean sample (SYNTHETIC)": "clean_sample.xlsx", "Messy sample (SYNTHETIC)": "messy_sample.xlsx",
           "Real public sample (REAL, OPM)": "real_opm_sample.xlsx"}

st.set_page_config(page_title="SmartHR reporting", page_icon=":bar_chart:", layout="wide")
views.style()


def load(filename: str, content: bytes, origin: str = "Your upload") -> None:
    """Read and clean a file into this browser session only. Nothing is saved or shared."""
    st.session_state.pop("data", None)
    try:
        kind, tables = read_tables(filename, content)
        data = {"name": filename, "kind": kind, "origin": origin}
        if kind == "company":
            result = cleaning.clean(tables)
            if result.tables["Employees"].empty:
                raise UploadError("No usable employee rows: every row had an invalid ID or hire date.")
            data.update(result=result, db=kpis.database(result.tables))
        else:
            data["tables"] = tables
        st.session_state["data"] = data
    except UploadError as error:
        st.session_state["error"] = str(error)
    except Exception:  # last resort: the visitor gets a message, the log gets the detail
        log.exception("Could not process an uploaded file")
        st.session_state["error"] = "Something in this file could not be processed. Compare it with the template."


def load_sample() -> None:
    """Load the sample chosen in the sidebar. Used by both "Try with sample data" buttons."""
    sample = st.session_state.get("sample", next(iter(SAMPLES)))
    st.session_state.pop("error", None)
    load(SAMPLES[sample], (ROOT / "data" / "raw" / SAMPLES[sample]).read_bytes(), sample)


with st.sidebar:
    st.title("SmartHR")
    st.caption("Monthly HR reporting")
    st.warning("Public demo. **Do not upload real employee data.** Files are processed in memory for your session "
               "and are not kept.")
    upload = st.file_uploader("Upload Excel or CSV", type=["xlsx", "csv"])
    if upload is not None and st.session_state.get("upload_id") != upload.file_id:
        st.session_state["upload_id"] = upload.file_id
        st.session_state.pop("error", None)
        load(upload.name, upload.getvalue())
    st.selectbox("Sample file", list(SAMPLES), key="sample")
    st.button("Try with sample data", type="primary", width="stretch", on_click=load_sample)
    st.download_button("Download Excel template", (ROOT / "data" / "raw" / "template.xlsx").read_bytes(),
                       "smarthr_template.xlsx", width="stretch", on_click="ignore")
    data = st.session_state.get("data")
    page = st.radio("Module", views.PAGES) if data else None

if "error" in st.session_state:
    st.error(st.session_state["error"])
if not data:
    views.welcome(load_sample)
else:
    views.show(page, data)
