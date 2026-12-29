import pandas as pd
import streamlit as st

from audit import AuditLog
from checker import run_checks
from datagen import make_demo
from report import build_pdf
from selftest import run_selftest

st.set_page_config(page_title="TrustTrail", page_icon="🌿", layout="wide")

# ---------- session state ----------
ss = st.session_state
for k, v in {"df": None, "audit": AuditLog(), "verified": {}, "selftest": None, "source": ""}.items():
    ss.setdefault(k, v)


def load(df, source):
    ss.df, ss.source, ss.verified, ss.selftest = df, source, {}, None
    ss.audit = AuditLog()
    ss.audit.add("DATA_LOADED", f"{source}: {len(df)} records")


st.title("🌿 TrustTrail: Carbon Data Integrity Engine")
st.caption("Can we trust the number before we use it? Upload data, see trust scores, fix flagged records, export a verification report.")

# ---------- sidebar: upload ----------
with st.sidebar:
    st.header("1. Upload data")
    up = st.file_uploader("CSV of bills, fuel, travel records", type=["csv"])
    if up is not None and ss.source != f"upload:{up.name}":
        load(pd.read_csv(up), f"upload:{up.name}")
    if st.button("Load sample campus data (with errors)"):
        load(make_demo(), "sample (synthetic)")
    st.markdown("**Expected columns:** record_id, category (electricity / fuel), entity, month (YYYY-MM), quantity, unit, "
                "vehicle_km (fuel), building_area_m2 (electricity), invoice_id")
    st.info("Sample data is synthetic and has errors injected on purpose.")

if ss.df is None:
    st.warning("Load the sample data from the sidebar, or upload your own CSV, to begin.")
    st.stop()

# ---------- run checks ----------
res = run_checks(ss.df)
for rid, note in ss.verified.items():
    m = res["record_id"] == rid
    res.loc[m, "status"] = "Verified"
    res.loc[m, "trust_score"] = 90
    res.loc[m, "evidence_needed"] = f"Verified: {note}"

ICON = {"Trusted": "🟢 Trusted", "Verified": "🔵 Verified", "Review": "🟠 Review", "Needs proof": "🔴 Needs proof"}
res["status_label"] = res["status"].map(ICON)

# ---------- summary tiles ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Records checked", len(res))
c2.metric("Trusted / Verified (80+)", int(res["status"].isin(["Trusted", "Verified"]).sum()))
c3.metric("Needs review (50-79)", int((res["status"] == "Review").sum()))
c4.metric("Needs proof (below 50)", int((res["status"] == "Needs proof").sum()))

# ---------- flagged table ----------
st.subheader("2. Flagged records: why, and what evidence is needed")
flagged = res[~res["status"].isin(["Trusted", "Verified"])].sort_values("trust_score")
cols = ["record_id", "category", "entity", "month", "quantity", "unit", "trust_score", "status_label", "why_flagged", "evidence_needed"]
if flagged.empty:
    st.success("No flagged records.")
else:
    st.dataframe(flagged[cols], width="stretch", hide_index=True)

# ---------- review & fix ----------
st.subheader("3. Review and fix")
if not flagged.empty:
    f1, f2, f3 = st.columns([1, 2, 1])
    rid = f1.selectbox("Flagged record", list(flagged["record_id"]))
    note = f2.text_input("Evidence attached (e.g. bill number, meter photo ref)")
    f3.write("")
    f3.write("")
    if f3.button("Attach evidence and mark verified"):
        if note.strip():
            ss.verified[rid] = note.strip()
            ss.audit.add("RECORD_VERIFIED", f"{rid}: {note.strip()}")
            st.rerun()
        else:
            st.error("Enter the evidence reference first.")
else:
    st.caption("Nothing to fix.")

# ---------- self-test ----------
st.subheader("4. Self-Test Mode")
st.caption("Injects known errors into a COPY of your data and measures how many TrustTrail catches.")
if st.button("Run Self-Test"):
    ss.selftest = run_selftest(ss.df)
    s = ss.selftest
    ss.audit.add("SELF_TEST", f"caught {s['caught']} of {s['total']}, false alarms {s['false_alarms']}")
if ss.selftest:
    s = ss.selftest
    a, b = st.columns([1, 2])
    a.metric("Injected errors caught", f"{s['caught']} of {s['total']}")
    a.metric("False alarms on clean records", f"{s['false_alarms']} of {s['clean_checked']}")
    b.dataframe(s["by_type"], width="stretch", hide_index=True)

# ---------- PDF export ----------
st.subheader("5. Export PDF report")
pdf = build_pdf(res, ss.selftest, ss.audit, org=f"Source: {ss.source}")
st.download_button("Export PDF Report", data=pdf, file_name="TrustTrail_Verification_Report.pdf", mime="application/pdf")

# ---------- audit log ----------
with st.expander("Audit trail (hash chain)"):
    st.write(f"Entries: {len(ss.audit.entries)}  |  Chain valid: **{ss.audit.verify()}**")
    st.code(f"Head hash: {ss.audit.head()}")
    st.dataframe(pd.DataFrame(ss.audit.entries), width="stretch", hide_index=True)
