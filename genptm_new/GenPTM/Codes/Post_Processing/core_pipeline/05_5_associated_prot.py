"""5_associated_prot.py

Resolves the remaining implicit links.

Handles cases where a site's protein wasn't explicitly linked by the grammar rules, using character-offset proximity instead.

Expects: 4_site_protein_pairs.xlsx (step 4).
Produces: 5_detected_protein.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd
import numpy as np
import re
from pathlib import Path

# ---------- CONFIG ----------
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/4_detected_entity.xlsx"
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/5_detected_protein.xlsx"
# ----------------------------

def pick_id_col(cols):
    """Prefer pmid; fall back to docid. Returns lowercase name."""
    cl = {c.lower(): c for c in cols}
    if "pmid" in cl: return cl["pmid"]
    if "docid" in cl: return cl["docid"]
    raise ValueError("Need a 'pmid' or 'docId' column.")

def get_offset_col(df):
    """Find the mis-spelled 'entitiy_offset' (preferred) or a correctly spelled variant."""
    for cand in ["entitiy_offset", "entity_offset", "detected_entity_offset"]:
        if cand in df.columns:
            return cand
    raise ValueError("Could not find an offset column (expected 'entitiy_offset').")

def split_pipe(s):
    """Split a pipe-delimited string into a list, trimming spaces; returns [] for NaN/empty."""
    if pd.isna(s): return []
    parts = [p.strip() for p in str(s).split("|")]
    return [p for p in parts if p != ""]

def to_int_or_none(x):
    try:
        return int(str(x).strip())
    except Exception:
        return None

# --- load ---
df = pd.read_excel(INPUT_XLSX)
# normalize cols to lowercase for safety
df = df.rename(columns={c: c.lower() for c in df.columns})

# required columns
id_col = pick_id_col(df.columns)   # 'pmid' or 'docid'
if "sent_index" not in df.columns:
    raise ValueError("Missing 'sent_index' column.")
if "detected_entity" not in df.columns:
    raise ValueError("Missing 'detected_entity' column.")
if "rule" not in df.columns:
    raise ValueError("Missing 'rule' column.")
for c in ["protein_start", "protein_end", "protein"]:
    if c not in df.columns:
        raise ValueError(f"Missing '{c}' column.")
offset_col = get_offset_col(df)

# types / cleaning
df[id_col] = df[id_col].astype(str).str.strip()
df["sent_index"] = pd.to_numeric(df["sent_index"], errors="coerce")
df["protein_start"] = pd.to_numeric(df["protein_start"], errors="coerce")
df["protein_end"]   = pd.to_numeric(df["protein_end"], errors="coerce")

# output cols
if "detected_protein" not in df.columns:
    df["detected_protein"] = ""
if "protein_rule" not in df.columns:
    df["protein_rule"] = ""

# group by (pmid, sent_index)
for (doc_key, sidx), grp in df.groupby([id_col, "sent_index"], dropna=False):
    # collect protein spans in this sentence
    prot_rows = grp.dropna(subset=["protein_start", "protein_end"])
    proteins = []
    for ridx, r in prot_rows.iterrows():
        try:
            p_start = int(r["protein_start"])
            p_end   = int(r["protein_end"])
        except Exception:
            continue
        if pd.isna(r.get("protein")) or str(r["protein"]).strip() == "":
            continue
        proteins.append((ridx, str(r["protein"]).strip(), p_start, p_end))

    if not proteins:
        continue

    # iterate rows in this group that have detected entities + offsets
    for ridx, row in grp.iterrows():
        det_list = split_pipe(row.get("detected_entity", ""))
        off_list = split_pipe(row.get(offset_col, ""))
        rule_list = split_pipe(row.get("rule", ""))

        if not det_list or not off_list:
            continue

        # align lengths safely
        L = min(len(det_list), len(off_list), len(rule_list) if rule_list else len(off_list))
        if L == 0:
            continue

        detected_proteins = []
        protein_rules = []
        seen_pairs = set()  # (protein, rule) to avoid exact duplicates while preserving order

        for j in range(L):
            off = to_int_or_none(off_list[j])
            if off is None:
                continue
            rule_j = rule_list[j] if j < len(rule_list) else ""

            # check membership in any protein span
            for _, p_name, p_start, p_end in proteins:
                if p_start <= off < p_end:
                    key = (p_name, rule_j)
                    if key not in seen_pairs:
                        seen_pairs.add(key)
                        detected_proteins.append(p_name)
                        protein_rules.append(rule_j)

        if detected_proteins:
            df.at[ridx, "detected_protein"] = " | ".join(detected_proteins)
            df.at[ridx, "protein_rule"]     = " | ".join(protein_rules)

# save
Path(OUTPUT_XLSX).parent.mkdir(parents=True, exist_ok=True)
df.to_excel(OUTPUT_XLSX, index=False)
print(f"Wrote: {OUTPUT_XLSX}")
