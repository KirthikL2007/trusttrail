"""TrustTrail checker: validation rules, duplicate detection, anomaly detection,
cross-source consistency checks, and a 0-100 trust score per record."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

EXPECTED_UNIT = {"electricity": "kWh", "fuel": "litres"}
REQUIRED = ["record_id", "category", "entity", "month", "quantity", "unit"]
ELEC_INTENSITY_RANGE = (2.0, 30.0)   # kWh per m2 per month (plausible band)
FUEL_KMPL_RANGE = (2.5, 25.0)        # km per litre (plausible band)


def _flag(flags, i, code, reason, evidence, penalty):
    flags[i].append({"code": code, "reason": reason, "evidence": evidence, "penalty": penalty})


def run_checks(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy().reset_index(drop=True)
    for col in ["vehicle_km", "building_area_m2", "invoice_id"]:
        if col not in d.columns:
            d[col] = np.nan
    d["quantity"] = pd.to_numeric(d["quantity"], errors="coerce")
    d["vehicle_km"] = pd.to_numeric(d["vehicle_km"], errors="coerce")
    d["building_area_m2"] = pd.to_numeric(d["building_area_m2"], errors="coerce")
    d["category"] = d["category"].astype(str).str.strip().str.lower()
    flags = {i: [] for i in d.index}

    # 1. Missing / unreadable required fields
    for i, row in d.iterrows():
        missing = [c for c in REQUIRED if pd.isna(row[c]) or str(row[c]).strip() == ""]
        if missing:
            _flag(flags, i, "MISSING", f"Required field missing or unreadable: {', '.join(missing)}",
                  "Original bill or record containing the missing field", 40)

    # 2. Zero / negative quantity
    for i in d.index[d["quantity"].notna() & (d["quantity"] <= 0)]:
        _flag(flags, i, "NONPOSITIVE", f"Quantity is zero or negative ({d.at[i, 'quantity']:g})",
              f"Meter reading or fuel bill for {d.at[i, 'month']}", 45)

    # 3. Unit mismatch
    for i, row in d.iterrows():
        exp = EXPECTED_UNIT.get(row["category"])
        u = str(row["unit"]).strip()
        if exp and u and u.lower() != "nan" and u.lower() != exp.lower():
            _flag(flags, i, "UNIT", f"Unit '{u}' does not match expected '{exp}' for {row['category']}",
                  "Bill showing the unit actually used", 30)

    # 4. Cross-source: electricity vs building area
    for i, row in d[(d["category"] == "electricity")].iterrows():
        if pd.notna(row["quantity"]) and pd.notna(row["building_area_m2"]) and row["building_area_m2"] > 0 and row["quantity"] > 0:
            inten = row["quantity"] / row["building_area_m2"]
            lo, hi = ELEC_INTENSITY_RANGE
            if not (lo <= inten <= hi):
                _flag(flags, i, "AREA_MISMATCH",
                      f"Electricity use of {inten:.1f} kWh/m2 is implausible for this building's area (expected {lo:g}-{hi:g})",
                      f"Meter reading or utility bill for {row['month']}", 40)

    # 5. Cross-source: fuel vs vehicle distance
    for i, row in d[(d["category"] == "fuel")].iterrows():
        if pd.notna(row["quantity"]) and pd.notna(row["vehicle_km"]) and row["quantity"] > 0 and row["vehicle_km"] > 0:
            kmpl = row["vehicle_km"] / row["quantity"]
            lo, hi = FUEL_KMPL_RANGE
            if not (lo <= kmpl <= hi):
                _flag(flags, i, "FUEL_KM_MISMATCH",
                      f"Fuel ({row['quantity']:g} L) does not match distance driven ({row['vehicle_km']:g} km): {kmpl:.1f} km/L",
                      f"Fuel purchase bills and vehicle logbook for {row['month']}", 40)

    # 6. Duplicates (same invoice id, or same category/entity/month/quantity). First occurrence is kept.
    inv = d["invoice_id"].astype(str)
    dup_inv = d["invoice_id"].notna() & inv.duplicated(keep="first")
    dup_key = d.duplicated(subset=["category", "entity", "month", "quantity"], keep="first") & d["quantity"].notna()
    for i in d.index[dup_inv | dup_key]:
        if dup_inv[i]:
            first = d.index[(inv == inv[i])][0]
            why = f"Duplicate invoice id {inv[i]} (first seen in record {d.at[first, 'record_id']})"
        else:
            first = d.index[(d["category"] == d.at[i, "category"]) & (d["entity"] == d.at[i, "entity"]) &
                            (d["month"] == d.at[i, "month"]) & (d["quantity"] == d.at[i, "quantity"])][0]
            why = f"Same entity, month and quantity as record {d.at[first, 'record_id']}"
        _flag(flags, i, "DUPLICATE", why, "Original invoice copy, or proof this is a separate purchase", 50)

    # 7. Sudden change vs previous month, and 8. robust z-score outlier (per category + entity)
    d["_ratio"] = np.nan
    d["_mom"] = 0.0
    for (cat, ent), g in d.groupby(["category", "entity"]):
        g = g.sort_values("month")
        q = g["quantity"]
        prev = q.shift(1)
        mom = ((q - prev) / prev.replace(0, np.nan)).fillna(0.0)
        d.loc[g.index, "_mom"] = mom
        med = q.median()
        d.loc[g.index, "_ratio"] = q / med if med and med > 0 else np.nan
        for i in g.index:
            m = mom[i]
            if pd.notna(d.at[i, "quantity"]) and (m < -0.5 or m > 1.0):
                _flag(flags, i, "SUDDEN_CHANGE", f"Usage changed {m * 100:+.0f}% vs previous month",
                      "Meter reading or a note explaining the change", 25)
        valid = q.dropna()
        if len(valid) >= 6:
            mad = max(np.median(np.abs(valid - valid.median())), 0.05 * valid.median())  # floor avoids over-sensitivity
            if mad > 0:
                for i in g.index:
                    if pd.notna(q[i]):
                        z = 0.6745 * (q[i] - valid.median()) / mad
                        if abs(z) > 3.5:
                            _flag(flags, i, "OUTLIER", f"Statistical outlier for {ent} (robust z = {z:.1f})",
                                  "Meter reading or bill for this month", 25)

    # 9. Isolation Forest (per category), small penalty only
    for cat, g in d.groupby("category"):
        g = g[g["quantity"].notna() & g["_ratio"].notna()]
        if len(g) >= 20:
            X = g[["_ratio", "_mom"]].values
            pred = IsolationForest(n_estimators=200, contamination=0.04, random_state=42).fit_predict(X)
            for i, p in zip(g.index, pred):
                if p == -1:
                    _flag(flags, i, "ISO_FOREST", "Isolation Forest marks this record as unusual compared with similar records",
                          "Supporting bill or reading", 15)

    scores, why, ev = [], [], []
    for i in d.index:
        fl = flags[i]
        scores.append(max(0, 100 - sum(f["penalty"] for f in fl)))
        why.append("; ".join(f["reason"] for f in fl))
        seen = []
        for f in fl:
            if f["evidence"] not in seen:
                seen.append(f["evidence"])
        ev.append("; ".join(seen))
    out = df.copy().reset_index(drop=True)
    out["trust_score"] = scores
    out["status"] = np.where(out["trust_score"] >= 80, "Trusted", np.where(out["trust_score"] >= 50, "Review", "Needs proof"))
    out["why_flagged"] = why
    out["evidence_needed"] = ev
    return out
