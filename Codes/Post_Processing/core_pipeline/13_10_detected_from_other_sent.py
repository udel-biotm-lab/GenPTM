"""10_detected_from_other_sent.py

Resolves cross-sentence references.

Handles the coreference cases from Section 3.3.1 where a site or protein's substrate is only named in a different sentence of the same abstract.

Expects: 9_final_output.xlsx (step 12).
Produces: 10_protein_cross_sent.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


#!/usr/bin/env python3


import pandas as pd
from pathlib import Path

# ---------------- CONFIG ----------------
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/9_final_site_and_protein.xlsx"
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/10_protein_cross_sent.xlsx"
# ----------------------------------------

# ---- Helpers ----
def to_pipe_list(s):
    """Split a pipe-delimited string into a list, trimming spaces, ignoring empties/NA."""
    if pd.isna(s):
        return []
    return [p.strip() for p in str(s).split("|") if p.strip()]

def join_unique_ordered(items):
    """Join items preserving first-occurrence order and removing duplicates/empties."""
    seen = set()
    out = []
    for x in items:
        if not x or str(x).strip() == "":
            continue
        if x not in seen:
            seen.add(x)
            out.append(x)
    return " | ".join(out)

def find_sheet(dfs, target_name_fallback_idx):
    """
    Find a sheet by exact name 'Sheet1'/'Sheet2' if present; otherwise fallback to
    a given index (0 or 1). Returns (sheet_name, df).
    """
    names = list(dfs.keys())
    if "Sheet1" in dfs:
        if target_name_fallback_idx == 0:
            return "Sheet1", dfs["Sheet1"]
    if "Sheet2" in dfs:
        if target_name_fallback_idx == 1:
            return "Sheet2", dfs["Sheet2"]
    # fallback by index (safe if sheet order came from our earlier script)
    idx = max(0, min(target_name_fallback_idx, len(names)-1))
    return names[idx], dfs[names[idx]]

def pick_col(df, target_lower):
    """Return the actual column name in df matching the given lowercase name."""
    mapping = {str(c).strip().lower(): c for c in df.columns}
    if target_lower not in mapping:
        raise ValueError(f"Missing required column '{target_lower}' in sheet.")
    return mapping[target_lower]

# ---- Load workbook ----
dfs = pd.read_excel(INPUT_XLSX, sheet_name=None)
s1_name, sheet1 = find_sheet(dfs, target_name_fallback_idx=0)
s2_name, sheet2 = find_sheet(dfs, target_name_fallback_idx=1)

# ---- Required columns (use lowercase match but keep original names) ----
pmid_col        = pick_col(sheet1, "pmid")
sent_index_col  = pick_col(sheet1, "sent_index")
site_col        = pick_col(sheet1, "site")
det_prot_col    = pick_col(sheet1, "detected_protein")
rule_col        = pick_col(sheet1, "protein_rule")

# Ensure Sheet2 has the same base columns
_ = pick_col(sheet2, "pmid")
_ = pick_col(sheet2, "sent_index")
_ = pick_col(sheet2, "site")

# ---- Normalize types for matching ----
for df in (sheet1, sheet2):
    # normalize pmid to string and sent_index to numeric
    df[pmid_col] = df[pmid_col].astype(str).str.strip()
    df[sent_index_col] = pd.to_numeric(df[sent_index_col], errors="coerce")
    # create normalized site for robust equality
    df["_site_norm"] = df[site_col].astype(str).str.strip()

# ---- Build per-(pmid,site) lookup from Sheet1 (keep row order ascending by sent_index) ----
sheet1_sorted = sheet1.sort_values([pmid_col, site_col, sent_index_col, det_prot_col], kind="mergesort")

# Group indices of Sheet1 rows by (pmid, site_norm) to speed filtering
from collections import defaultdict
idx_by_key = defaultdict(list)
for i, r in sheet1_sorted.iterrows():
    key = (r[pmid_col], r["_site_norm"])
    idx_by_key[key].append(i)

# ---- Add two new columns to Sheet2 ----
sheet2["detected_prot_from_other_sent"] = ""
sheet2["associated_rule"] = ""

# ---- For each Sheet2 row, pull proteins/rules for same pmid & site from *other* sentences in Sheet1 ----
filled = 0
for i, r in sheet2.iterrows():
    pmid  = str(r[pmid_col]).strip()
    sidx  = r[sent_index_col]
    sitev = str(r["_site_norm"])

    if pd.isna(sidx) or sitev == "":
        continue

    key = (pmid, sitev)
    if key not in idx_by_key:
        continue

    prot_accum = []
    rule_accum = []

    # iterate over all Sheet1 rows for this (pmid, site)
    for j in idx_by_key[key]:
        r1 = sheet1_sorted.loc[j]
        # skip same sentence index: "other sentence" only
        if pd.notna(r1[sent_index_col]) and r1[sent_index_col] == sidx:
            continue

        prot_accum.extend(to_pipe_list(r1.get(det_prot_col, "")))
        rule_accum.extend(to_pipe_list(r1.get(rule_col, "")))

    prot_out = join_unique_ordered(prot_accum)
    rule_out = join_unique_ordered(rule_accum)

    if prot_out or rule_out:
        sheet2.at[i, "detected_prot_from_other_sent"] = prot_out
        sheet2.at[i, "associated_rule"] = rule_out
        filled += 1

print(f"Filled cross-sentence proteins/rules for {filled} Sheet2 rows.")

# ---- Write new workbook (Sheet1 unchanged, Sheet2 augmented) ----
Path(OUTPUT_XLSX).parent.mkdir(parents=True, exist_ok=True)
with pd.ExcelWriter(OUTPUT_XLSX, engine="xlsxwriter") as xw:
    sheet1.to_excel(xw, index=False, sheet_name=s1_name[:31] or "Sheet1")
    sheet2.to_excel(xw, index=False, sheet_name=s2_name[:31] or "Sheet2")

print(f"Wrote: {OUTPUT_XLSX}")
