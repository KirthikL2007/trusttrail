"""Self-Test Mode: inject known errors into a COPY of the data and measure how many the checker catches."""
import pandas as pd
from checker import run_checks
from datagen import inject_errors


def run_selftest(df: pd.DataFrame, seed=11, n_each=3) -> dict:
    base = run_checks(df)
    clean_ids = set(base.loc[base["why_flagged"] == "", "record_id"])
    d2, truth = inject_errors(df, seed=seed, n_each=n_each, dup_prefix="T")
    res = run_checks(d2).set_index("record_id")
    rows, caught_all, total_all = [], 0, 0
    injected = set()
    for etype, ids in truth.items():
        injected |= set(ids)
        caught = int((res.loc[ids, "trust_score"] < 80).sum()) if ids else 0
        rows.append({"error_type": etype, "injected": len(ids), "caught": caught,
                     "detection_rate": f"{(100 * caught / len(ids)) if ids else 0:.0f}%"})
        caught_all += caught
        total_all += len(ids)
    # False alarms: previously-clean rows that now score <80, excluding the injected rows and their
    # same-entity neighbouring months (a bad value legitimately makes the next month's change look odd).
    months = sorted(res["month"].dropna().unique())
    pos = {m: k for k, m in enumerate(months)}
    skip = set()
    for rid in injected:
        r = res.loc[rid]
        k = pos.get(r["month"])
        if k is not None:
            for kk in (k - 1, k, k + 1):
                if 0 <= kk < len(months):
                    skip.add((r["category"], r["entity"], months[kk]))
    cand = [i for i in res.index if i in clean_ids and i not in injected
            and (res.at[i, "category"], res.at[i, "entity"], res.at[i, "month"]) not in skip]
    false_alarms = int((res.loc[cand, "trust_score"] < 80).sum())
    clean_checked = len(cand)
    return {"caught": caught_all, "total": total_all, "by_type": pd.DataFrame(rows),
            "false_alarms": false_alarms, "clean_checked": clean_checked}
