"""prepare_before_1.py

A one-off helper for building the input step 1 expects, useful when you're onboarding a brand-new PTM type.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import pandas as pd

# Load files
sentence_df = pd.read_excel("/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/sentence_details_test.xlsx")
entity_df = pd.read_excel("/home/shovan/nlputils/EDG_framework/Noun_Phrase/Inputs/Final_Methylation_Test.xlsx")

# Standardize column names to lowercase
sentence_df.columns = [c.lower() for c in sentence_df.columns]
entity_df.columns = [c.lower() for c in entity_df.columns]

# Rename for alignment
sentence_df = sentence_df.rename(columns={"docid": "pmid"})
entity_df = entity_df.rename(columns={"sent_index": "sent_index"})  # just in case

# Merge sent_text into entity_df
merged_df = entity_df.merge(
    sentence_df[["pmid", "sent_index", "sent_text"]],
    on=["pmid", "sent_index"],
    how="left"
)

# Find missing (pmid, sent_index) pairs
entity_keys = set(zip(entity_df["pmid"], entity_df["sent_index"]))
sentence_keys = set(zip(sentence_df["pmid"], sentence_df["sent_index"]))
missing_keys = sentence_keys - entity_keys

# Extract and construct new rows
new_rows_raw = sentence_df[
    sentence_df.apply(lambda row: (row["pmid"], row["sent_index"]) in missing_keys, axis=1)
][["pmid", "sent_index", "sent_text"]].copy()

# Add empty values for other columns
new_rows_raw["entity"] = ""
new_rows_raw["protein"] = ""
new_rows_raw["site"] = ""
new_rows_raw["instance_no"] = 0

# Ensure column order
column_order = ["pmid", "sent_index", "sent_text", "entity", "protein", "site", "instance_no"]
merged_df = merged_df.reindex(columns=column_order)
new_rows_final = new_rows_raw[column_order]

# Combine and sort
final_df = pd.concat([merged_df, new_rows_final], ignore_index=True)
final_df = final_df.sort_values(by=["pmid", "sent_index"]).reset_index(drop=True)
final_df = final_df.drop_duplicates()
# Save final result
final_df.to_excel("/home/shovan/nlputils/EDG_framework/Noun_Phrase/Inputs/input_sumo_nedd_test.xlsx", index=False)
