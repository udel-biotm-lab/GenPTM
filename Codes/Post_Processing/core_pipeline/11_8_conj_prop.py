"""8_conj_prop.py

Propagates across conjunction lists.

Extends resolved associations to conjunctively listed sites/proteins found back in step 2.

Expects: 7_is_a_propagated.xlsx (step 10).
Produces: 8_conj_propagation.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd
import numpy as np
from pathlib import Path

# ---------------- CONFIG ----------------
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/7_is_a_propagated.xlsx"
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/8_conj_propagation.xlsx"
# ----------------------------------------

def pick_id_col(cols):
    cl = {c.lower(): c for c in cols}
    if "pmid" in cl: return cl["pmid"]
    if "docid" in cl: return cl["docid"]
    raise ValueError("Need an ID column: 'pmid' or 'docId'.")

def split_pipe(s):
    if pd.isna(s): return []
    return [p.strip() for p in str(s).split("|") if p.strip() != ""]

def join_pipe(items):
    return " | ".join(items)

def has_site(row, site_col):
    val = row.get(site_col, np.nan)
    return isinstance(val, str) and val.strip() != ""

def is_yes(val):
    return isinstance(val, str) and val.strip().lower() == "yes"

def is_empty(val):
    if pd.isna(val): return True
    return all(p.strip() == "" for p in str(val).split("|"))

# ---- Load ----
df = pd.read_excel(INPUT_XLSX)
# keep original column names for output, but build lowercase map
lower = {c.lower(): c for c in df.columns}

# required columns (case-insensitive)
id_col            = pick_id_col(df.columns)
sent_index_col    = lower.get("sent_index")
site_col          = lower.get("site")
detected_col      = lower.get("detected_protein")
rule_col          = lower.get("protein_rule")
conj_col          = lower.get("conj")

for need, name in [("sent_index", sent_index_col), ("site", site_col),
                   ("detected_protein", detected_col), ("protein_rule", rule_col),
                   ("conj", conj_col)]:
    if name is None:
        raise ValueError(f"Missing required column: {need}")

# normalize key types
df[id_col] = df[id_col].astype(str).str.strip()
df[sent_index_col] = pd.to_numeric(df[sent_index_col], errors="coerce")

# ---- Propagate within each (pmid/docId, sent_index) ----
for (doc_key, sidx), grp in df.groupby([id_col, sent_index_col], dropna=False):
    # Sources: site rows that already have detected_protein (non-empty)
    sources = []
    for ridx, r in grp.iterrows():
        if not has_site(r, site_col):
            continue
        if is_empty(r.get(detected_col)):
            continue
        if not is_yes(r.get(conj_col, "")):   # <- ADD this to require conj == "Yes" for sources too
            continue
        # build (protein -> rule) pairs aligned by index
        prots = split_pipe(r.get(detected_col, ""))
        rules = split_pipe(r.get(rule_col, ""))
        L = min(len(prots), len(rules)) if rules else len(prots)
        # If rules list is shorter or empty, pair with "" (still append +conj)
        for i, p in enumerate(prots):
            rule_i = rules[i] if (rules and i < len(rules)) else ""
            sources.append((p, rule_i))

    if not sources:
        continue

    # Build ordered unique propagation list: protein + (rule + '+conj')
    seen = set()
    prop_proteins = []
    prop_rules    = []
    for p, rname in sources:
        if p in seen:  # keep first rule encountered for a given protein
            continue
        seen.add(p)
        prop_proteins.append(p)
        prop_rules.append((rname.strip() + "+conj") if rname.strip() else "conj")

    if not prop_proteins:
        continue

    # Targets: OTHER site rows in this sentence with conj == 'Yes' and empty detected_protein
    for ridx, r in grp.iterrows():
        if not has_site(r, site_col):
            continue
        if not is_yes(r.get(conj_col, "")):
            continue
        if not is_empty(r.get(detected_col)):
            continue  # only fill when no detection already present

        df.at[ridx, detected_col] = join_pipe(prop_proteins)
        df.at[ridx, rule_col]     = join_pipe(prop_rules)

# ---- Save ----
Path(OUTPUT_XLSX).parent.mkdir(parents=True, exist_ok=True)
df.to_excel(OUTPUT_XLSX, index=False)
print(f"Wrote: {OUTPUT_XLSX}")
