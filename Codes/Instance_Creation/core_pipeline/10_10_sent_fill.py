"""10_sent_fill.py

Attaches the sentence text.

Fills in the full sentence text for every candidate-entity row and flags any row whose sentence index couldn't be matched.

Expects: updated_row_site_gene_sep.xlsx (step 9) and sentence_details.xlsx (step 2).
Produces: for_html_excel.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd

# Load the Excel files
updated_rows_path = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/updated_row_site_gene_sep.xlsx"
sentence_details_path = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/sentence_details_test.xlsx"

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
output_file = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/for_html_excel.xlsx"
final_df.to_excel(output_file, index=False)

print(f"Final expanded data saved to: {output_file}")
