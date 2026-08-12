"""11_associate_protein.py

Merges in the cross-sentence links.

Folds the cross-sentence associations from step 13 back onto the base site table.

Expects: 9_final_output.xlsx and 10_protein_cross_sent.xlsx.
Produces: 11_annot_sent_with_assoc_protein.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


#!/usr/bin/env python3
import os
import pandas as pd

FILE1 = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/1_annot_sent.xlsx"             # base file (has pmid, sent_index, site)
FILE2 = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/10_protein_cross_sent.xlsx"     # has two sheets
OUT   = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/11_annot_sent_with_assoc_protein.xlsx"

# ---------- helpers ----------
def lower_strip_cols(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [c.strip().lower() for c in df.columns]
    return df

def ensure_cols(df: pd.DataFrame, cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns {missing}. Present: {list(df.columns)}")

def build_key(df: pd.DataFrame) -> pd.Series:
    # Cast to string and strip to avoid dtype/space mismatches
    k = df[["pmid", "sent_index", "site"]].astype(str)
    return (k["pmid"].str.strip() + "||" +
            k["sent_index"].str.strip() + "||" +
            k["site"].str.strip())

def uniq_join(series, sep="; "):
    # Flatten, split on common separators, deduplicate while keeping order
    seen = set()
    out = []
    for v in series.dropna().astype(str):
        # split by ; , | (optional spaces)
        parts = [p.strip() for p in re.split(r"[;,|]", v) if p.strip()]
        for p in parts:
            if p and p.lower() not in seen:
                seen.add(p.lower())
                out.append(p)
    return sep.join(out) if out else pd.NA

import re

# ---------- load base ----------
df1 = pd.read_excel(FILE1)
df1 = lower_strip_cols(df1)
ensure_cols(df1, ["pmid", "sent_index", "site"])

# Keep original order; add a join key
df1["_key"] = build_key(df1)

# ---------- load the two sheets (robust to naming) ----------
# Try explicit names first
try:
    df2_s1 = pd.read_excel(FILE2, sheet_name="Sheet1")
    df2_s2 = pd.read_excel(FILE2, sheet_name="Sheet2")
except Exception:
    # Fallback: load all and pick first two sheets
    all_sheets = pd.read_excel(FILE2, sheet_name=None)
    sheet_names = list(all_sheets.keys())
    if len(sheet_names) < 2:
        raise ValueError(f"{FILE2} must contain at least two sheets.")
    df2_s1 = all_sheets[sheet_names[0]]
    df2_s2 = all_sheets[sheet_names[1]]

df2_s1 = lower_strip_cols(df2_s1)
df2_s2 = lower_strip_cols(df2_s2)

# Required columns
ensure_cols(df2_s1, ["pmid", "sent_index", "site", "detected_protein"])
ensure_cols(df2_s2, ["pmid", "sent_index", "site", "detected_prot_from_other_sent"])

# Build keys in sheet data
df2_s1["_key"] = build_key(df2_s1)
df2_s2["_key"] = build_key(df2_s2)

# Aggregate per key (handle possible many-to-one)
agg_s1 = (df2_s1
          .groupby("_key", dropna=False)["detected_protein"]
          .apply(lambda s: uniq_join(s))
          .reset_index())

agg_s2 = (df2_s2
          .groupby("_key", dropna=False)["detected_prot_from_other_sent"]
          .apply(lambda s: uniq_join(s))
          .reset_index())

# Left-merge onto df1
tmp = df1.merge(agg_s1, on="_key", how="left")
tmp = tmp.merge(agg_s2, on="_key", how="left")

# Combine into Associated_Protein (union of unique tokens from both)
def combine_proteins(a, b):
    if pd.isna(a) and pd.isna(b):
        return pd.NA
    # join with delimiter, then uniq again
    joined = "; ".join([x for x in [str(a) if not pd.isna(a) else "", 
                                    str(b) if not pd.isna(b) else ""] if x])
    return uniq_join(pd.Series([joined]))

tmp["Associated_Protein"] = tmp.apply(
    lambda r: combine_proteins(r.get("detected_protein"), r.get("detected_prot_from_other_sent")),
    axis=1
)

# Clean up helper columns
tmp = tmp.drop(columns=["_key", "detected_protein", "detected_prot_from_other_sent"], errors="ignore")

# Save
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
tmp.to_excel(OUT, index=False)

print(f"✅ Wrote: {OUT}")
print("Preview columns:", list(tmp.columns))
print(tmp.head(10))
