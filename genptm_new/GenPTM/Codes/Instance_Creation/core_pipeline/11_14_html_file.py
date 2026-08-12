"""14_html_file.py

Builds a reviewable HTML file.

Turns the annotated sentences into a single HTML page, one section per PMID, with candidate proteins and sites highlighted in colour -- this is what a curator actually looks at and corrects.

Expects: for_html_excel.xlsx (step 10).
Produces: output_abstracts_with_sites_proteins.html.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import pandas as pd
import re

# Load the Excel file
file_path = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/for_html_excel.xlsx"
df = pd.read_excel(file_path)

# Function to clean text by removing markup for genes and sites
def clean_text(sentence):
    sentence = re.sub(r'\[P\](.*?)\[/P\]', r'\1', sentence)
    sentence = re.sub(r'\[S\](.*?)\[/S\]', r'\1', sentence)
    return sentence

# Clean sentences
df['sentence'] = df['sentence'].apply(clean_text)

# Aggregate genes and sites
def aggregate_entities(group):
    genes = '|'.join(set('|'.join(group['gene'].dropna().astype(str)).split('|')))
    sites = '|'.join(set('|'.join(group['site'].dropna().astype(str)).split('|')))
    return pd.Series({'genes': genes, 'sites': sites})

# Apply aggregation
grouped = df.groupby(['docid', 'sentenceindex', 'sentence']).apply(aggregate_entities).reset_index()

# Function to highlight genes and sites in a sentence
def highlight_sentence(row):
    sentence = row['sentence']
    for gene in row['genes'].split('|'):
        if gene:
            sentence = re.sub(rf'\b{re.escape(gene)}\b', f'<span style="color:red;">{gene}</span>', sentence)
    for site in row['sites'].split('|'):
        if site:
            sentence = re.sub(rf'\b{re.escape(site)}\b', f'<span style="color:blue;">{site}</span>', sentence)
    return sentence

# Apply highlighting
grouped['highlighted_sentence'] = grouped.apply(highlight_sentence, axis=1)

# Generate HTML
html_content = '''
<html>
<head>
    <title>Annotation for Acetylation</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; }
        .header { display: flex; justify-content: space-between; align-items: center; }
        .legend { background: #f0f0f0; padding: 10px; border: 1px solid #ccc; font-size: 0.8em; white-space: nowrap; }
        .item { display: inline; margin-right: 5px; }
        .red { color: red; font-weight: bold; }
        .blue { color: blue; font-weight: bold; }
        hr { margin-top: 20px; }
    </style>
</head>
<body>
    <div class="header">
        <h1>Annotation for Acetylation</h1>
        <div class="legend">
            <span class="item"><span class="red">Proteine</span></span>|
            <span class="item"><span class="blue">Site</span></span>
        </div>
    </div>
'''

# Sort by docid and sentenceindex
grouped.sort_values(by=['docid', 'sentenceindex'], inplace=True)

# Output sentences grouped by PMID
for docid, group in grouped.groupby('docid'):
    html_content += f'<h2>PMID: {docid}</h2>'
    for _, row in group.iterrows():
        html_content += f'<p>{row["sentenceindex"]}. {row["highlighted_sentence"]}</p>'
    html_content += '<hr>'

# Close HTML tags
html_content += '</body></html>'

# Save HTML content to a file
output_html_path = "/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/output_abstracts_with_sites_proteins.html"
with open(output_html_path, 'w') as file:
    file.write(html_content)

print(f"HTML file created successfully at: {output_html_path}")
