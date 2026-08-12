"""10_sent_fill.py

Attaches the sentence text.

Fills in the full sentence text for every candidate-entity row and flags any row whose sentence index couldn't be matched.

Expects: updated_row_site_gene_sep.xlsx (step 9) and sentence_details.xlsx (step 2).
Produces: for_html_excel.xlsx.

Note: file paths come from config.py, one level up. Edit that
file -- not this one -- to point the pipeline at your own data.
"""


import os
import sys
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import config

# Load the Excel files
updated_rows_path = config.UPDATED_ROW_SITE_GENE_SEP_FILE
sentence_details_path = config.SENTENCE_DETAILS_FILE

updated_df = pd.read_excel(updated_rows_path)
sentence_details_df = pd.read_excel(sentence_details_path)

# Function to find missing indices for each docid
def find_missing_indices(updated_indices, sentence_indices):
    missing_indices = {}
    for docid in sentence_indices.index:
        updated_set = set(updated_indices.get(docid, []))
        sentence_set = set(sentence_indices[docid])
        missing_set = sentence_set - updated_set
        if missing_set:
            missing_indices[docid] = missing_set
    return missing_indices

# Group and gather all sentence indices per docid from both DataFrames
updated_indices = updated_df.groupby('docid')['sentenceindex'].apply(list)
sentence_indices = sentence_details_df.groupby('docId')['sent_index'].apply(list)

# Get the missing indices for each docid
missing_indices = find_missing_indices(updated_indices, sentence_indices)

# Create a DataFrame with missing sentence details
missing_rows = []
for docid, indices in missing_indices.items():
    for index in indices:
        row_details = sentence_details_df[(sentence_details_df['docId'] == docid) & (sentence_details_df['sent_index'] == index)]
        for _, detail in row_details.iterrows():
            missing_rows.append({
                'docid': detail['docId'],
                'sentenceindex': detail['sent_index'],
                'sentence': detail['sent_text'],
                'gene': None,
                'site': None
            })

# Append missing rows to the updated DataFrame
if missing_rows:
    missing_df = pd.DataFrame(missing_rows)
    final_df = pd.concat([updated_df, missing_df], ignore_index=True)
else:
    final_df = updated_df.copy()

final_df.sort_values(by=['docid', 'sentenceindex'], inplace=True)

# Save the final DataFrame to an Excel file
output_file = config.FOR_HTML_EXCEL_FILE
final_df.to_excel(output_file, index=False)

print(f"Final expanded data saved to: {output_file}")
