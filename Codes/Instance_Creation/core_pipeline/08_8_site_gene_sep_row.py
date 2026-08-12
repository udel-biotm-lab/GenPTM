"""8_site_gene_sep_row.py

One entity per row.

Explodes the combined table so every candidate protein or site mention gets its own row -- this is the one-marked-entity-per-instance setup shown in Fig. 2 of the paper.

Expects: output_combined_data.xlsx (step 7).
Produces: row_site_gene_sep.xlsx.

Note: file paths come from config.py, one level up. Edit that
file -- not this one -- to point the pipeline at your own data.
"""


import os
import sys
import pandas as pd
import re

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import config

# Load the Excel file
file_path = config.COMBINED_DATA_FILE
df = pd.read_excel(file_path, sheet_name='Sheet1')

def split_and_mark_individual_mentions_no_duplicates(df):
    rows = []
    marked_sentences = set()  # A set to track unique (sentence, gene/site) pairs to avoid duplicates

    # Iterate over each row of the DataFrame
    for _, row in df.iterrows():
        genes = str(row['gene']).split('|') if pd.notna(row['gene']) else []
        sites = str(row['site']).split('|') if pd.notna(row['site']) else []
        
        # Process each gene separately
        for gene in set(genes):  # Use set to ensure unique processing per gene
            gene_mentions = list(re.finditer(rf'\b{re.escape(gene.strip())}\b', row['sentence']))
            for i, match in enumerate(gene_mentions):
                start, end = match.span()
                marked_sentence = (
                    row['sentence'][:start] + f'[P]{gene.strip()}[/P]' + row['sentence'][end:]
                )
                
                # Check if this sentence with this specific marking has been added before
                if (marked_sentence, gene.strip()) not in marked_sentences:
                    rows.append({
                        'docid': row['docid'],
                        'sentenceindex': row['sentenceindex'],
                        'sentence': marked_sentence,
                        'gene': gene.strip(),
                        'site': None
                    })
                    marked_sentences.add((marked_sentence, gene.strip()))

        # Process each site separately
        for site in set(sites):  # Use set to ensure unique processing per site
            site_mentions = list(re.finditer(rf'\b{re.escape(site.strip())}\b', row['sentence']))
            for i, match in enumerate(site_mentions):
                start, end = match.span()
                marked_sentence = (
                    row['sentence'][:start] + f'[S]{site.strip()}[/S]' + row['sentence'][end:]
                )
                
                # Check if this sentence with this specific marking has been added before
                if (marked_sentence, site.strip()) not in marked_sentences:
                    rows.append({
                        'docid': row['docid'],
                        'sentenceindex': row['sentenceindex'],
                        'sentence': marked_sentence,
                        'gene': None,
                        'site': site.strip()
                    })
                    marked_sentences.add((marked_sentence, site.strip()))

    return pd.DataFrame(rows)

# Apply the function to split rows and mark individual mentions without duplicates
expanded_df = split_and_mark_individual_mentions_no_duplicates(df)

# Save the expanded DataFrame to a new Excel file
output_file = config.ROW_SITE_GENE_SEP_FILE
expanded_df.to_excel(output_file, index=False)

print(f"Expanded data saved to: {output_file}")
