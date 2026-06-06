# === Add Prediction to first file when keys match AND Prediction==1 in second file ===
import pandas as pd
import numpy as np

# --- Paths (change if needed) ---
FILE1 = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Inputs/Final_Set1_UFMylation.xlsx"            # base file: will receive the new 'Prediction' column
FILE2 = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Inputs/ufm_test_cls_predictions.xlsx"         # predictions file: must contain Prediction column
OUT   = "/home/shovan/nlputils/EDG_framework/Noun_Phrase/Inputs/Final_Set1_UFMylation_with_pred.xlsx"  # output

# --- Load ---
df1 = pd.read_excel(FILE1)
df2 = pd.read_excel(FILE2)

# --- Required columns check ---
req1 = {"PMID", "Sent_Index", "Instance_No"}
req2 = {"PMID", "Sent_Index", "Instance_No", "Prediction"}

missing1 = req1 - set(df1.columns)
missing2 = req2 - set(df2.columns)
if missing1:
    raise ValueError(f"First file missing columns: {sorted(missing1)}")
if missing2:
    raise ValueError(f"Second file missing columns: {sorted(missing2)}")

# --- Normalize key types to robustly match (cast to string & strip) ---
def norm_keys(df):
    k = df[["PMID", "Sent_Index", "Instance_No"]].astype(str)
    return (k["PMID"].str.strip() + "||" +
            k["Sent_Index"].str.strip() + "||" +
            k["Instance_No"].str.strip())

df1["_key"] = norm_keys(df1)
df2["_key"] = norm_keys(df2)

# --- Define what counts as "Prediction == 1" robustly ---
# Handles numeric 1 and string "1"; if your second file uses string labels (e.g., "UFMylated"),
# you can extend the condition below.
def is_one(x):
    # numeric 1
    if pd.api.types.is_number(x):
        return int(x) == 1
    # strings like "1"
    s = str(x).strip().lower()
    return s == "1"

df2["_pred_is_one"] = df2["Prediction"].map(is_one).fillna(False)

# Keep only keys with Prediction==1
keys_pred1 = set(df2.loc[df2["_pred_is_one"], "_key"])

# --- Add Prediction column to df1: 1 if key in keys_pred1 else 0 ---
df1["Prediction"] = np.where(df1["_key"].isin(keys_pred1), 1, 0)

# --- Clean up helper column and save ---
df1.drop(columns=["_key"], inplace=True)
df1.to_excel(OUT, index=False)

print(f"✅ Wrote: {OUT}")
print(df1[["PMID","Sent_Index","Instance_No","Prediction"]].head(10))
