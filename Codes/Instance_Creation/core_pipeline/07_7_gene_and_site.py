"""7_gene_and_site.py

Merges genes and sites.

Combines the sentence-indexed gene/protein annotations with the filtered site annotations into one table of candidate entities per sentence.

Expects: updated_gene_annotations.json (step 6) and the filtered site JSON (step 4).
Produces: output_combined_data.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import os
import json
import pandas as pd
import re

base_dir = os.path.dirname(os.path.abspath(__file__))
gene_json_file = os.path.join(base_dir, '../Outputs/updated_gene_annotations.json')
site_json_file = os.path.join(base_dir, '../Outputs/filtered_pmid_results.json')
sentence_file = os.path.join(base_dir, '../Outputs/sentence_details_test.xlsx')
combine_xlsx_file = os.path.join(base_dir, '../Outputs/output_combined_data.xlsx')

# Load the JSON files
with open(gene_json_file, 'r') as file:
    gene_annotations = json.load(file)

with open(site_json_file, 'r') as file:
    site_annotations = json.load(file)

# Load the Excel sheet
sentence_data = pd.read_excel(sentence_file)

# Ensure sentence_data has lowercase columns for easier matching
sentence_data.columns = [col.lower() for col in sentence_data.columns]

# Create a DataFrame for the output
output_data = pd.DataFrame(columns=['docid', 'sentenceindex', 'sentence', 'gene', 'site'])
#output_data = pd.DataFrame(columns=['docid', 'sentenceindex', 'sentence', 'gene'])

# Define the regex pattern for matching "hydrox*" (case-insensitive)
#ptm_pattern = re.compile(r'\w*prenyl\w*', re.IGNORECASE)

# Combine data from gene_annotations and site_annotations
for _, row in sentence_data.iterrows():
    doc_id = str(row['docid'])
    sentence_index = row['sent_index']
    sentence = row['sent_text']

    genes = []
    sites = []

    print(f"Processing docId: {doc_id}, sentenceIndex: {sentence_index}, sentence: {sentence}")

    # Check for gene annotations matching the doc_id and sentence_index
    for gene_annotation in gene_annotations:
        if gene_annotation['docId'] == doc_id and gene_annotation.get('sentenceIndex') == sentence_index:
            genes.append(gene_annotation['entityText'])
            print(f"Matched gene: {gene_annotation['entityText']}")


    
    # Check for site annotations matching the doc_id and sentence_index
    for site_annotation in site_annotations:
        if 'docId' in site_annotation and site_annotation['docId'] == doc_id:
            for entity in site_annotation.get('entity', []):
                if entity.get('sentenceIndex') == sentence_index and entity.get('entityType') == 'SpecificSite' or entity.get('entityType') == 'AminoAcid':
                    sites.append(entity.get('entityText', ''))
                    print(f"Matched site: {entity.get('entityText', '')}")
    
    # Extract PTM terms using the regex pattern from the sentence
    #ptm_terms = ptm_pattern.findall(sentence)
    #print(f"PTM terms found: {ptm_terms}")

    #if genes or sites:
    if genes:
        row_data = {
            'docid': doc_id,
            'sentenceindex': sentence_index,
            'sentence': sentence,
            'gene': ' | '.join(genes),
            'site': ' | '.join(sites)
        }
        output_data = pd.concat([output_data, pd.DataFrame([row_data])], ignore_index=True)

        # Debug print
        print(f"Added row: {row_data}")

# Debug print for final DataFrame
print(output_data)

# Save the output DataFrame to an Excel file
output_data.to_excel(combine_xlsx_file, index=False)

print("Excel sheet has been generated successfully.")
