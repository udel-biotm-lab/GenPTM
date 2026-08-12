"""9_final_output.py

Collapses to abstract-level predictions.

Reduces the per-mention table down to unique Protein, Site, and <Protein, Site> predictions per abstract -- the unit Table 2 is built on.

Expects: 8_conj_propagation.xlsx (step 11).
Produces: 9_final_output.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd
import numpy as np
from pathlib import Path

# ---------------- CONFIG ----------------
INPUT_XLSX  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/8_conj_propagation.xlsx"
OUTPUT_XLSX = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Outputs/UFM/9_final_site_and_protein.xlsx"
# ----------------------------------------

def pick_id_col(cols):
    """Prefer pmid; fall back to docid. Return the *actual* column name found."""
    cl = {c.lower(): c for c in cols}
    if "pmid" in cl: return cl["pmid"]
    if "docid" in cl: return cl["docid"]
    raise ValueError("Need an ID column: 'pmid' or 'docId'.")

def split_pipe(s):
    """Split a pipe-delimited string into a list, trimming spaces."""
    if pd.isna(s): return []
    parts = [p.strip() for p in str(s).split("|")]
    return [p for p in parts if p != ""]

def ordered_unique(iterable):
    """Keep first occurrence order."""
    seen = set()
    out = []
    for x in iterable:
        if x not in seen and str(x).strip() != "":
            seen.add(x)
            out.append(x)
    return out

def pick_sentence_text(group_df, colname):
    """Pick a single sentence text for a group: prefer the longest non-empty in `colname`."""
    if colname not in group_df.columns:
        return ""
    s = group_df[colname].dropna().astype(str)
    if s.empty:
        return ""
    s = s.sort_values(key=lambda x: x.str.len(), ascending=False)
    return s.iloc[0]

# ---- Load & normalize ----
df = pd.read_excel(INPUT_XLSX)
id_col = pick_id_col(df.columns)

# standardize helper views
cols_lower = {c.lower(): c for c in df.columns}
need_cols = [
    "sent_index", "site", "protein",
    "detected_protein", "protein_rule",
    "annotated_sent_text", "sent_text"  # <- we need BOTH
]
for nc in need_cols:
    if nc not in cols_lower:
        raise ValueError(f"Missing required column: {nc}")

sent_index_col    = cols_lower["sent_index"]
site_col          = cols_lower["site"]
protein_col       = cols_lower["protein"]
detected_prot_col = cols_lower["detected_protein"]
protein_rule_col  = cols_lower["protein_rule"]
annot_text_col    = cols_lower["annotated_sent_text"]
plain_text_col    = cols_lower["sent_text"]

# Coerce types
df[id_col] = df[id_col].astype(str).str.strip()
df[sent_index_col] = pd.to_numeric(df[sent_index_col], errors="coerce")

# ---- Precompute sentence-level caches per (pmid/docid, sent_index) ----
group_key_cols = [id_col, sent_index_col]
grouped = df.groupby(group_key_cols, dropna=False)

# Map: (id, sidx) -> list of all protein mentions in that sentence (unique, ordered)
proteins_by_sent = {}
# Map (annotated): (id, sidx) -> annotated_sent_text (pick longest)
annot_text_by_sent = {}
# Map (plain): (id, sidx) -> sent_text (pick longest)
plain_text_by_sent = {}

for key, g in grouped:
    prot_list = g[protein_col].dropna().astype(str).str.strip().tolist()
    proteins_by_sent[key]   = ordered_unique(prot_list)
    annot_text_by_sent[key] = pick_sentence_text(g, annot_text_col)
    plain_text_by_sent[key] = pick_sentence_text(g, plain_text_col)

def get_sent_proteins(doc, sidx):
    return proteins_by_sent.get((doc, sidx), [])

def get_annot_text(doc, sidx):
    return annot_text_by_sent.get((doc, sidx), "")

def get_plain_text(doc, sidx):
    return plain_text_by_sent.get((doc, sidx), "")

# ---- SHEET 1: only site rows where a protein was detected ----
def has_any_value(s):
    if pd.isna(s): 
        return False
    return any(p.strip() for p in str(s).split("|"))

site_rows_mask = df[site_col].astype(str).str.strip().ne("") & df[site_col].notna()
detected_mask  = df[detected_prot_col].apply(has_any_value)
sheet1_mask = site_rows_mask & detected_mask

sheet1 = df.loc[sheet1_mask, [id_col, sent_index_col, annot_text_col, site_col, detected_prot_col, protein_rule_col]].copy()
sheet1 = sheet1.rename(columns={
    id_col: "pmid",
    sent_index_col: "sent_index",
    annot_text_col: "annotated_sent_text",
    site_col: "site",
    detected_prot_col: "detected_protein",
    protein_rule_col: "protein_rule",
})

# ---- SHEET 2: site rows where detected_protein empty OR other proteins present in same sentence ----
records = []
for idx, row in df.loc[site_rows_mask].iterrows():
    doc = str(row[id_col]).strip()
    sidx = row[sent_index_col]
    if pd.isna(sidx):
        continue

    site_val = str(row[site_col]).strip()
    ann_sent_text = str(row.get(annot_text_col, "") if not pd.isna(row.get(annot_text_col)) else "")

    proteins_in_same = get_sent_proteins(doc, sidx)
    detected_list = split_pipe(row.get(detected_prot_col, ""))

    others = [p for p in proteins_in_same if p not in detected_list]

    cond_no_detected = len(detected_list) == 0
    cond_has_others  = len(others) > 0
    if not (cond_no_detected or cond_has_others):
        continue

    prev_idx = sidx - 1 if pd.notna(sidx) else np.nan
    proteins_prev = get_sent_proteins(doc, prev_idx) if pd.notna(prev_idx) else []
    prev_sent_text = get_plain_text(doc, prev_idx) if pd.notna(prev_idx) else ""

    prot_title = [] if sidx == 0 else get_sent_proteins(doc, 0)
    title_sent_text = get_plain_text(doc, 0)

    prot_first = [] if sidx == 1 else get_sent_proteins(doc, 1)
    first_sent_text = get_plain_text(doc, 1)

    prot_second = [] if sidx == 2 else get_sent_proteins(doc, 2)
    second_sent_text = get_plain_text(doc, 2)

    rec = {
        "pmid": doc,
        "sent_index": sidx,
        "annotated_sent_text": ann_sent_text,   # current row's annotated sentence
        "site": site_val,
        "other_proteins_same_sent": " | ".join(ordered_unique(others)),
        "proteins_prev_sent": " | ".join(ordered_unique(proteins_prev)),
        "prev_sent_text": prev_sent_text,       # <-- plain sent_text
        "protein_mention_in_title": " | ".join(ordered_unique(prot_title)),
        "title_sent_text": title_sent_text,     # <-- plain sent_text
        "protein_mention_in_first_sent": " | ".join(ordered_unique(prot_first)),
        "first_sent_text": first_sent_text,     # <-- plain sent_text
        "protein_mention_in_second_sent": " | ".join(ordered_unique(prot_second)),
        "second_sent_text": second_sent_text,   # <-- plain sent_text
    }
    records.append(rec)

sheet2 = pd.DataFrame.from_records(records, columns=[
    "pmid", "sent_index", "annotated_sent_text", "site",
    "other_proteins_same_sent",
    "proteins_prev_sent", "prev_sent_text",
    "protein_mention_in_title", "title_sent_text",
    "protein_mention_in_first_sent", "first_sent_text",
    "protein_mention_in_second_sent", "second_sent_text",
])

# (Optional) sort outputs for readability
def safe_sort_key(s):
    s = str(s)
    num = "".join(ch for ch in s if ch.isdigit())
    return (s, int(num) if num.isdigit() else 0)

sheet1 = sheet1.sort_values(by=["pmid", "sent_index"], key=lambda col: col.map(safe_sort_key) if col.name=="pmid" else col)
sheet2 = sheet2.sort_values(by=["pmid", "sent_index"], key=lambda col: col.map(safe_sort_key) if col.name=="pmid" else col)

# ---- Remove overlaps: rows in Sheet2 that also appear in Sheet1 on (pmid, sent_index, annotated_sent_text)
if not sheet1.empty and not sheet2.empty:
    dedup_keys = ["pmid", "sent_index", "annotated_sent_text"]
    s1_keys = sheet1[dedup_keys].drop_duplicates()
    sheet2 = (
        sheet2.merge(s1_keys.assign(__in_sheet1__=1), on=dedup_keys, how="left")
              .loc[lambda d: d["__in_sheet1__"].isna()]
              .drop(columns="__in_sheet1__")
              .reset_index(drop=True)
    )

# ---- Write two sheets ----
Path(OUTPUT_XLSX).parent.mkdir(parents=True, exist_ok=True)
with pd.ExcelWriter(OUTPUT_XLSX, engine="xlsxwriter") as xw:
    sheet1.to_excel(xw, index=False, sheet_name="Sheet1")
    sheet2.to_excel(xw, index=False, sheet_name="Sheet2")

print(f"Wrote: {OUTPUT_XLSX}")
print(f"Sheet1 rows: {len(sheet1)}, Sheet2 rows: {len(sheet2)}")
