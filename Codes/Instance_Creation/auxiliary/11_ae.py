"""11_ae.py

An earlier attempt at marking anaphoric mentions ('this protein', 'these residues') -- a precursor to the coreference resolution described in Section 3.3.1. Not part of the current pipeline.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import pandas as pd
import re

# Load the Excel file
file_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/for_html_excel.xlsx'
df = pd.read_excel(file_path)

# Function to mark and clean an anaphoric entity in a sentence
def mark_and_clean(sentence, entity):
    # Escape special regex characters in entity
    escaped_entity = re.escape(entity)
    # Mark the entity with [AE] tags
    sentence_marked = re.sub(r'\b' + escaped_entity + r'\b', f'[AE]{entity}[/AE]', sentence)
    # Remove [P] and [/P], [S] and [/S] tags
    sentence_cleaned = re.sub(r'\[/?[PS]\]', '', sentence_marked)
    return sentence_cleaned

# Function to find all anaphoric entities
def find_anaphoric_entities(sentence):
    entities = set()
    # Patterns for 'its', 'itself', and descriptive phrases
    patterns = [
        r'\bits\b', r'\bitself\b',
        r'\b(this|these|the|several|some|few|many|different|two|three|four|five)\s+\w*\s*(residue|site|protein|gene|residues|sites|proteins|genes|position|positions)\b'
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, sentence, re.IGNORECASE):
            if isinstance(match.group(), tuple):
                entities.add(" ".join(match.group()))
            else:
                entities.add(match.group())
    return list(entities)

# Initialize a new DataFrame to store the results
result_df = pd.DataFrame(columns=df.columns.tolist() + ['Anaphoric Entity'])

# Process each row in the DataFrame
for index, row in df.iterrows():
    sentence = row['sentence']
    anaphoric_entities = find_anaphoric_entities(sentence)
    
    if anaphoric_entities:
        for entity in anaphoric_entities:
            processed_sentence = mark_and_clean(sentence, entity)
            new_row = row.copy()
            new_row['sentence'] = processed_sentence
            new_row['Anaphoric Entity'] = entity
            # Nullify 'gene' and 'site' columns for new AE-specific rows
            new_row['gene'] = None
            new_row['site'] = None
            result_df = pd.concat([result_df, pd.DataFrame([new_row])], ignore_index=True)
    # Add the original row to ensure it remains in the dataset
    result_df = pd.concat([result_df, pd.DataFrame([row])], ignore_index=True)

# Save the result to a new Excel file
output_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/processed_with_anaphoric_entity.xlsx'
result_df.to_excel(output_path, index=False)