"""PDF Verification Report (reportlab)."""
import io, datetime
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

GREEN = colors.HexColor("#1F4D2B")


def build_pdf(result, selftest=None, audit=None, org="Campus / SME (demo data)") -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                            topMargin=1.5 * cm, bottomMargin=1.5 * cm, title="TrustTrail Verification Report")
    ss = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=ss["Normal"], fontSize=8, leading=10)
    h1 = ParagraphStyle("h1", parent=ss["Title"], textColor=GREEN, fontSize=20, alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=GREEN)
    P = lambda t: Paragraph(escape(str(t)), small)
    st = []
    st.append(Paragraph("TrustTrail Verification Report", h1))
    st.append(Paragraph(f"Organisation: {escape(org)} &nbsp;|&nbsp; Generated: {datetime.datetime.now():%Y-%m-%d %H:%M}", ss["Normal"]))
    st.append(Spacer(1, 10))

    n = len(result)
    trusted = int(result["status"].isin(["Trusted", "Verified"]).sum())
    review = int((result["status"] == "Review").sum())
    proof = int((result["status"] == "Needs proof").sum())
    st.append(Paragraph("1. Summary", h2))
    t = Table([["Records checked", "Trusted / Verified (80+)", "Needs review (50-79)", "Needs proof (below 50)"],
               [n, trusted, review, proof]], colWidths=[6 * cm] * 4)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                           ("FONTSIZE", (0, 1), (-1, 1), 14)]))
    st.append(t)
    st.append(Spacer(1, 10))

    st.append(Paragraph("2. Flagged records, reasons and evidence needed", h2))
    fl = result[~result["status"].isin(["Trusted", "Verified"])].sort_values("trust_score")
    data = [["Record", "Entity", "Month", "Score", "Why flagged", "Evidence needed"]]
    for _, r in fl.iterrows():
        data.append([P(r["record_id"]), P(r["entity"]), P(r["month"]), P(r["trust_score"]), P(r["why_flagged"]), P(r["evidence_needed"])])
    if len(data) == 1:
        data.append([P("-"), P("-"), P("-"), P("-"), P("No flagged records"), P("-")])
    t = Table(data, colWidths=[1.6 * cm, 3 * cm, 2 * cm, 1.4 * cm, 10 * cm, 7.4 * cm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F6EE")])]))
    st.append(t)
    st.append(Spacer(1, 10))

    st.append(Paragraph("3. Self-Test result", h2))
    if selftest:
        st.append(Paragraph(f"Controlled errors injected into a copy of the data: <b>{selftest['caught']} of {selftest['total']}</b> caught. "
                            f"False alarms on clean records: {selftest['false_alarms']} of {selftest['clean_checked']}.", ss["Normal"]))
        bt = selftest["by_type"]
        data = [list(bt.columns)] + bt.astype(str).values.tolist()
        t = Table(data, colWidths=[6 * cm, 3 * cm, 3 * cm, 4 * cm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -1), 0.4, colors.grey)]))
        st.append(t)
    else:
        st.append(Paragraph("Self-Test was not run for this report.", ss["Normal"]))
    st.append(Spacer(1, 10))

    st.append(Paragraph("4. Audit trail", h2))
    if audit and audit.entries:
        st.append(Paragraph(f"Entries: {len(audit.entries)} &nbsp;|&nbsp; Chain valid: {audit.verify()}", ss["Normal"]))
        st.append(Paragraph(f"Head hash: {audit.head()}", small))
    else:
        st.append(Paragraph("No audit entries.", ss["Normal"]))
    st.append(Spacer(1, 8))
    st.append(Paragraph("Trust scores indicate whether a record needs proof. They are not a judgement of any organisation's honesty.", small))
    doc.build(st)
    return buf.getvalue()
