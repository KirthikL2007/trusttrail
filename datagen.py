"""Synthetic campus dataset + controlled error injection (used by the demo and by Self-Test Mode)."""
import numpy as np
import pandas as pd
from checker import run_checks

BUILDINGS = {"Admin Block": 2500, "Library": 4200, "Engineering Block": 6000, "Hostel A": 3300, "Sports Complex": 5200}
VEHICLES = {"Bus-01": (5.0, 2500), "Bus-02": (6.0, 2000), "Car-01": (14.0, 1800), "Van-01": (12.0, 1500)}
MONTHS = [f"2025-{m:02d}" for m in range(1, 13)]


def make_clean(seed=7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows, n = [], 0
    for b, area in BUILDINGS.items():
        for k, mth in enumerate(MONTHS):
            inten = 8.0 * (1 + 0.15 * np.sin(2 * np.pi * k / 12)) * (1 + rng.normal(0, 0.05))
            qty = round(area * inten, 0)
            n += 1
            rows.append(dict(record_id=f"R{n:03d}", category="electricity", entity=b, month=mth, quantity=qty, unit="kWh",
                             vehicle_km=np.nan, building_area_m2=area, invoice_id=f"INV-{n:04d}", vendor="BESCOM",
                             amount_inr=round(qty * 8.5)))
    for v, (kmpl, km0) in VEHICLES.items():
        for mth in MONTHS:
            km = round(km0 * (1 + rng.normal(0, 0.08)))
            qty = round(km / kmpl * (1 + rng.normal(0, 0.04)), 1)
            n += 1
            rows.append(dict(record_id=f"R{n:03d}", category="fuel", entity=v, month=mth, quantity=qty, unit="litres",
                             vehicle_km=km, building_area_m2=np.nan, invoice_id=f"INV-{n:04d}", vendor="IndianOil",
                             amount_inr=round(qty * 95)))
    return pd.DataFrame(rows)


def inject_errors(df: pd.DataFrame, seed=11, n_each=3, dup_prefix="D"):
    """Return (copy of df with controlled errors, {error_type: [record_ids]}). Only clean rows are used."""
    rng = np.random.default_rng(seed)
    base = run_checks(df)
    clean = base[base["why_flagged"] == ""]
    elec = list(clean[clean["category"] == "electricity"]["record_id"])
    fuel = list(clean[clean["category"] == "fuel"]["record_id"])
    rng.shuffle(elec)
    rng.shuffle(fuel)
    d = df.copy().reset_index(drop=True)
    truth = {}

    def take(pool, k):
        out = [pool.pop() for _ in range(min(k, len(pool)))]
        return out

    def edit(ids, fn):
        for rid in ids:
            i = d.index[d["record_id"] == rid][0]
            fn(i)

    ids = take(elec, n_each); truth["10x typo"] = ids
    edit(ids, lambda i: d.at.__setitem__((i, "quantity"), d.at[i, "quantity"] * 10))
    ids = take(elec, n_each); truth["Sudden drop"] = ids
    edit(ids, lambda i: d.at.__setitem__((i, "quantity"), round(d.at[i, "quantity"] * 0.3)))
    ids = take(elec, n_each); truth["Wrong unit"] = ids
    edit(ids, lambda i: d.at.__setitem__((i, "unit"), "MWh"))
    ids = take(elec, n_each); truth["Missing value"] = ids
    edit(ids, lambda i: d.at.__setitem__((i, "quantity"), np.nan))
    ids = take(fuel, n_each); truth["Fuel vs km mismatch"] = ids
    edit(ids, lambda i: d.at.__setitem__((i, "quantity"), round(d.at[i, "quantity"] / 8, 1)))
    ids = take(fuel, n_each); truth["Negative value"] = ids
    edit(ids, lambda i: d.at.__setitem__((i, "quantity"), -abs(d.at[i, "quantity"])))

    pool = elec + fuel
    rng.shuffle(pool)
    dup_ids, new_rows = [], []
    for k, rid in enumerate(pool[:n_each]):
        r = d[d["record_id"] == rid].iloc[0].to_dict()
        r["record_id"] = f"{dup_prefix}{k + 1:03d}"
        new_rows.append(r)
        dup_ids.append(r["record_id"])
    if new_rows:
        d = pd.concat([d, pd.DataFrame(new_rows)], ignore_index=True)
    truth["Duplicate invoice"] = dup_ids
    return d, truth


def make_demo(seed=7) -> pd.DataFrame:
    """Sample dataset that already contains some errors, so the dashboard has something to show."""
    d, _ = inject_errors(make_clean(seed), seed=3, n_each=2)
    return d
