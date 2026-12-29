# TrustTrail — Carbon Data Integrity Engine

> **Can we trust the number before we use it?**

TrustTrail is a Streamlit web app that validates electricity and fuel activity records before they are used for carbon accounting or ESG reporting. It scores every record, explains why suspicious rows were flagged, lets reviewers attach evidence, verifies detection strength with Self-Test Mode, keeps a tamper-evident hash-chained audit trail, and exports a PDF verification report.

## Features

- **Data Upload & Demo Data**: Upload any CSV of bills/fuel records or load synthetic campus data with intentionally injected errors.
- **Automated Validation Rules**: Detects missing/unreadable fields, zero or negative quantities, unit mismatches (`kWh` for electricity, `litres` for fuel), and duplicate invoices/entries.
- **Cross-Source Consistency Checks**:
  - Electricity usage vs. building area (`2–30 kWh/m²` per month plausible band)
  - Fuel consumption vs. vehicle distance (`2.5–25 km/L` plausible band)
- **Anomaly Detection**: Flags sudden month-over-month jumps/drops, statistical outliers (robust z-score using MAD), and unusual records via **Isolation Forest** (`scikit-learn`).
- **Explainable Trust Scores (0–100)**:
  - **80+ (`Trusted` / `Verified`)** — Reliable
  - **50–79 (`Review`)** — Needs closer inspection
  - **Below 50 (`Needs proof`)** — Requires supporting evidence
- **Review & Verify Workflow**: Attach an evidence reference (e.g., bill number or meter photo ref) to mark flagged records as `Verified`.
- **Self-Test Mode**: Injects controlled errors into a *copy* of your dataset and reports how many TrustTrail catches along with false alarms on clean rows.
- **Hash-Chained Audit Trail**: SHA-256 hash chain recording data loads, verifications, and self-tests so tampering can be detected.
- **PDF Verification Report**: One-click export of a landscape A4 summary report powered by `reportlab`.

## Expected CSV Columns

| Column | Required | Description |
| :--- | :---: | :--- |
| `record_id` | Yes | Unique ID for the record |
| `category` | Yes | `electricity` or `fuel` |
| `entity` | Yes | Building or vehicle name |
| `month` | Yes | Billing month (`YYYY-MM`) |
| `quantity` | Yes | Numeric consumption value |
| `unit` | Yes | `kWh` (electricity) or `litres` (fuel) |
| `building_area_m2` | Optional | Floor area in m² (for electricity cross-check) |
| `vehicle_km` | Optional | Distance driven in km (for fuel cross-check) |
| `invoice_id` | Optional | Invoice reference (for duplicate detection) |

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Then open **http://localhost:8501** in your browser.

Try uploading `sample_campus_data_with_errors.csv` or `sample_campus_data_clean.csv`, or click **Load sample campus data (with errors)** in the sidebar.

## Running Tests

```bash
python3 -m unittest test_trusttrail.py -v
```

## Project Structure

- `app.py` — Streamlit dashboard UI
- `checker.py` — Validation rules, duplicate detection, cross-source checks, anomaly detection, and trust scoring
- `datagen.py` — Synthetic campus dataset generator and controlled error injection
- `selftest.py` — Self-Test Mode (measures error detection rate and false alarms)
- `audit.py` — SHA-256 hash-chained audit log
- `report.py` — PDF verification report builder (`reportlab`)
- `test_trusttrail.py` — Unit tests for core modules
- `sample_campus_data_clean.csv` / `sample_campus_data_with_errors.csv` — Sample CSV datasets

## Deploying

You can deploy this app directly to **Streamlit Community Cloud** by pushing this repository to GitHub, selecting `app.py` as the main file, and deploying.

---

*Note: Sample data is synthetic and includes intentionally injected errors for demonstration. Trust scores indicate whether a record needs supporting proof, not a judgement of an organisation's honesty.*
