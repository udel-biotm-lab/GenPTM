#!/usr/bin/env python3
import os
import sys
import re
import pandas as pd

# --- CONFIG: change these paths or pass them via CLI ---
# Default to working on the merged file with predictions
INPUT_PATH  = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Inputs/Final_Set1_UFMylation_with_pred.xlsx"
OUTPUT_PATH = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Inputs/Final_Set1_UFMylation_with_pred_cleaned.xlsx"

# If you want to pass paths: python script.py input.xlsx output.xlsx
if len(sys.argv) >= 2:
    INPUT_PATH = sys.argv[1]
if len(sys.argv) >= 3:
    OUTPUT_PATH = sys.argv[2]

KEEP_COLS = ["pmid", "sent_index", "sent_text", "entity", "protein", "site", "instance_no", "prediction"]

def read_any(path: str) -> pd.DataFrame:
    ext = os.path.splitext(path)[1].lower()
    if ext in [".xlsx", ".xls"]:
        return pd.read_excel(path)
    elif ext in [".csv", ".tsv"]:
        sep = "\t" if ext == ".tsv" else ","
        # try utf-8 first, fallback to ISO-8859-1
        try:
            return pd.read_csv(path, sep=sep)
        except UnicodeDecodeError:
            return pd.read_csv(path, sep=sep, encoding="ISO-8859-1")
    else:
        raise ValueError(f"Unsupported file type: {ext}")

def write_any(df: pd.DataFrame, path: str) -> None:
    ext = os.path.splitext(path)[1].lower()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if ext in [".xlsx", ".xls"]:
        df.to_excel(path, index=False)
    elif ext in [".csv", ".tsv"]:
        sep = "\t" if ext == ".tsv" else ","
        df.to_csv(path, index=False, sep=sep)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

def main():
    df = read_any(INPUT_PATH)

    # 1) lowercase all column names (strip whitespace too)
    df.columns = [c.strip().lower() for c in df.columns]

    # 2) rename 'sentence' -> 'sent_text' (if present)
    if "sentence" in df.columns and "sent_text" not in df.columns:
        df = df.rename(columns={"sentence": "sent_text"})

    # 3) remove [E] and [/E] from sent_text (if present)
    if "sent_text" in df.columns:
        df["sent_text"] = (
            df["sent_text"]
            .astype(str)
            .str.replace(r"\[/?E\]", "", regex=True)
            .str.replace(r"\s{2,}", " ", regex=True)  # collapse double spaces
            .str.strip()
        )

    # 4) ensure all KEEP_COLS exist (create empty if missing)
    for col in KEEP_COLS:
        if col not in df.columns:
            df[col] = pd.NA

    # 5) drop everything except KEEP_COLS (preserve order)
    df = df[KEEP_COLS]

    # 6) save
    write_any(df, OUTPUT_PATH)

    print(f"✅ Cleaned file saved to: {OUTPUT_PATH}")
    print("Columns:", list(df.columns))
    print(df.head(5))

if __name__ == "__main__":
    main()
