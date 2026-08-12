"""13_hedg_neg.py

Tags hedging words ('may', 'suggest') and negation. An exploratory script -- interesting for future filtering work, but not wired into the current flow.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import pandas as pd
import re

# Load the data from the Excel file
file_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/modified_processed_with_anaphoric_entity.xlsx'  # Update the path to your actual file
data = pd.read_excel(file_path)

# Define the patterns for hedging and negation terms
hedging_patterns = [r'potential', r'consensus', r'investigat\w*', r'studi\w*']
negation_patterns = [r'not', r'lack\w*', r'non\w*']

def find_terms(sentence, patterns):
    terms_found = []
    for pattern in patterns:
        # Find all matches of the pattern in the sentence
        matches = re.findall(pattern, sentence, flags=re.IGNORECASE)
        if matches:
            terms_found.extend(matches)
    # Join unique matches with "|"
    return '|'.join(sorted(set(terms_found)))

# Apply the function to find hedging and negation terms for each sentence
data['Hedging Terms'] = data['sentence'].apply(lambda x: find_terms(x, hedging_patterns))
data['Negation Terms'] = data['sentence'].apply(lambda x: find_terms(x, negation_patterns))

# Save the modified DataFrame back to an Excel file
output_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/hed_neg_modified_processed_with_anaphoric_entity.xlsx'  # Define the output file path
data.to_excel(output_path, index=False)

print("Processing complete. The output file has been saved.")
