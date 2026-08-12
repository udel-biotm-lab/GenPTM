"""12_ae_row.py

Explodes anaphora-annotated sentences into one row per mention. An alternate to 8_site_gene_sep_row.py that isn't currently used.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import pandas as pd
import re

def process_sentences(df):
    new_rows = []  # List to hold all new rows

    for _, row in df.iterrows():
        sentence = row['sentence']
        entity = row['Anaphoric Entity']
        
        if pd.notna(entity):
            # Remove existing [AE] tags
            clean_sentence = re.sub(r'\[/?AE\]', '', sentence)
            # Find all positions of the entity
            positions = [m.start() for m in re.finditer(r'\b' + re.escape(entity) + r'\b', clean_sentence)]

            for pos in positions:
                # Copy the row for each occurrence
                new_row = row.copy()
                # Tag only the current occurrence
                modified_sentence = (clean_sentence[:pos] + '[AE]' + clean_sentence[pos:pos+len(entity)] + '[/AE]' + 
                                     clean_sentence[pos+len(entity):])
                new_row['sentence'] = modified_sentence
                new_rows.append(new_row)
        else:
            # If no entity, add the original row
            new_rows.append(row)

    # Create a new DataFrame from the list of new rows
    new_df = pd.DataFrame(new_rows)

    # Remove duplicate rows, you can adjust the subset if necessary
    unique_df = new_df.drop_duplicates(subset=['sentence'])

    return unique_df

# Load the data from the Excel file
file_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/processed_with_anaphoric_entity.xlsx'  # Update the path to your file
data = pd.read_excel(file_path)

# Process the data
processed_data = process_sentences(data)

# Display the modified dataframe
print(processed_data.head())

# Optionally, save the modified data back to an Excel file
output_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/modified_processed_with_anaphoric_entity.xlsx'  # Define the path for the output file
processed_data.to_excel(output_path, index=False)
