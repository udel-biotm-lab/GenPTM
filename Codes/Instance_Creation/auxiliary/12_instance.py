"""12_instance.py

Another instance-creation approach, ordering entity mentions purely by their position in the sentence. Not called by run_pipeline.sh.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import pandas as pd
import re

# Load the Excel file
file_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/for_html_excel.xlsx'
data = pd.read_excel(file_path)

# Function to extract and order mentions by strict sentence position
def extract_mentions_by_position(row):
    sentence = row['sentence']
    
    # Initialize a list to capture all mentions with positions
    all_mentions = []

    # Find tagged mentions [P]...[/P] and [S]...[/S] with their positions in the sentence
    for m in re.finditer(r'\[P\](.*?)\[/P\]', sentence):
        all_mentions.append((m.start(), m.group(1)))
    for m in re.finditer(r'\[S\](.*?)\[/S\]', sentence):
        all_mentions.append((m.start(), m.group(1)))
    
    # Check for untagged 'gene' and 'site' mentions by locating their first appearance in the sentence
    if pd.notna(row['gene']):
        gene_pos = sentence.find(row['gene'])
        if gene_pos != -1:
            all_mentions.append((gene_pos, row['gene']))
    if pd.notna(row['site']):
        site_pos = sentence.find(row['site'])
        if site_pos != -1:
            all_mentions.append((site_pos, row['site']))

    # Sort all mentions strictly by position in the sentence
    ordered_mentions = [mention for pos, mention in sorted(all_mentions, key=lambda x: x[0])]

    return ordered_mentions

# Apply function to order mentions by sentence position, then explode into rows
data['Mentions'] = data.apply(extract_mentions_by_position, axis=1)
exploded_data = data.explode('Mentions')

# Assign instance numbers based on position within each sentence
exploded_data['Instance'] = exploded_data.groupby(['docid', 'sentenceindex']).cumcount() + 1

# Drop rows without mentions
exploded_data = exploded_data.dropna(subset=['Mentions'])

# Save the final data to a new Excel file
output_file_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/consistent_ordered_mentions_final.xlsx'
exploded_data.to_excel(output_file_path, index=False)

output_file_path
