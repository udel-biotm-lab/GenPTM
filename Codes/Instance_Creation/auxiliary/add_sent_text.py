"""add_sent_text.py

A small helper for joining an extracted-entities sheet back onto sentence_details.xlsx by PMID and sentence index. Handy on its own, just not part of the numbered sequence.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import pandas as pd
from pathlib import Path

# ---------- CONFIG: update these paths ----------
EXTRACTED_ENTITIES_XLSX = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/extracted_entities.xlsx"
SENTENCE_DETAILS_XLSX   = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/sentence_details_test.xlsx"
OUTPUT_XLSX             = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/entities_with_sentence.xlsx"
# ------------------------------------------------

def pick_id_col(cols):
    cols_lower = {c.lower(): c for c in cols}
    if "docid" in cols_lower:
        return cols_lower["docid"]
    if "pmid" in cols_lower:
        return cols_lower["pmid"]
    raise ValueError("Neither 'docId' nor 'PMID' present.")

def normalize(df: pd.DataFrame) -> pd.DataFrame:
    # lower-case column names, but keep original data
    df = df.rename(columns={c: c.lower() for c in df.columns})
    # harmonize id column to 'doc_key'
    if "docid" in df.columns:
        df["doc_key"] = df["docid"]
    elif "pmid" in df.columns:
        df["doc_key"] = df["pmid"]
    else:
        raise ValueError("Need a 'docId' or 'PMID' column.")
    # ensure sent_index exists
    if "sent_index" not in df.columns:
        raise ValueError("Need a 'sent_index' column.")
    # coerce types for join
    df["doc_key"] = df["doc_key"].astype(str).str.strip()
    df["sent_index"] = pd.to_numeric(df["sent_index"], errors="coerce")
    return df

# --- Load ---
ent = pd.read_excel(EXTRACTED_ENTITIES_XLSX)
sent = pd.read_excel(SENTENCE_DETAILS_XLSX)

ent = normalize(ent)
sent = normalize(sent)

# find the sentence text column in the sentence file
sent_text_col = None
for cand in ["sent_text", "sentence_text", "sentence"]:
    if cand in sent.columns:
        sent_text_col = cand
        break
if sent_text_col is None:
    raise ValueError("Sentence file needs a 'sent_text' (or 'sentence_text'/'sentence') column.")

# Deduplicate sentence rows per (doc_key, sent_index); prefer the longest sentence if duplicates
tmp = sent.dropna(subset=[sent_text_col]).copy()
tmp["__len__"] = tmp[sent_text_col].astype(str).str.len()
tmp = (tmp.sort_values(["doc_key", "sent_index", "__len__"], ascending=[True, True, False])
          .drop_duplicates(subset=["doc_key", "sent_index"], keep="first")
          .drop(columns="__len__"))

# Left-join sentences into entities
joined = ent.merge(
    tmp[["doc_key", "sent_index", sent_text_col]],
    on=["doc_key", "sent_index"],
    how="left",
    suffixes=("", "_from_sent")
)

# Decide the output sentence column:
# - if entities already had 'sent_text', keep it; otherwise, use the joined one
if "sent_text" in joined.columns:
    # only fill where missing/empty
    mask_need = joined["sent_text"].isna() | (joined["sent_text"].astype(str).str.strip() == "")
    joined.loc[mask_need, "sent_text"] = joined.loc[mask_need, sent_text_col]
else:
    joined = joined.rename(columns={sent_text_col: "sent_text"})

# Clean up any extra column if both existed
if sent_text_col in joined.columns and sent_text_col != "sent_text":
    joined = joined.drop(columns=[sent_text_col])

# Save
Path(OUTPUT_XLSX).parent.mkdir(parents=True, exist_ok=True)
joined.to_excel(OUTPUT_XLSX, index=False)

# Quick summary
filled = (joined["sent_text"].notna() & (joined["sent_text"].astype(str).str.strip() != "")).sum()
print(f"Rows with sent_text after join: {filled} / {len(joined)}")
print(f"Wrote: {OUTPUT_XLSX}")
