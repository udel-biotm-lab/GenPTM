"""8_site_gene_sep_row.py

One entity per row.

Explodes the combined table so every candidate protein or site mention gets its own row -- this is the one-marked-entity-per-instance setup shown in Fig. 2 of the paper.

Expects: output_combined_data.xlsx (step 7).
Produces: row_site_gene_sep.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd
import re

# Load the Excel file
file_path = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/output_combined_data.xlsx"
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
output_file = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/row_site_gene_sep.xlsx"
expanded_df.to_excel(output_file, index=False)

print(f"Expanded data saved to: {output_file}")
