"""11_abbrev.py

An earlier pass for merging an entity mention with a parenthetical alias right after it, e.g. 'p53 (TP53)'. Superseded by the alias handling built into annotation_file.py.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


import pandas as pd
import re

# Load your dataset
df = pd.read_excel('/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/for_html_excel.xlsx')

def find_and_merge_entities(sentence, entity):
    pattern = re.compile(r'\[([PS])\]([^\[\]]+?)\[/\1\]\s+\(([^\(\)]+?)\)')
    modified_sentence = sentence
    updated_entity = entity
    abbreviation_used = False

    matches = list(pattern.finditer(sentence))
    for match in matches:
        tag = match.group(1)
        full_name = match.group(2).strip()
        abbreviation = match.group(3).strip()
        merged_tag = f"[{tag}]{full_name} ({abbreviation})[/{tag}]"
        modified_sentence = modified_sentence.replace(match.group(0), merged_tag)
        if entity.strip() in {full_name, abbreviation}:
            updated_entity = f"{full_name} ({abbreviation})"
            abbreviation_used = True

    return modified_sentence, updated_entity, abbreviation_used

updated_data = []
seen_sentences = set()

for index, row in df.iterrows():
    gene = str(row['gene']) if pd.notna(row['gene']) else ""
    site = str(row['site']) if pd.notna(row['site']) else ""
    new_sentence, new_gene, gene_abbrev_used = find_and_merge_entities(row['sentence'], gene)
    new_sentence, new_site, site_abbrev_used = find_and_merge_entities(new_sentence, site)

    # Check if the modified sentence is a unique entry
    if new_sentence not in seen_sentences:
        updated_data.append([row['docid'], row['sentenceindex'], new_sentence, new_gene, new_site])
        seen_sentences.add(new_sentence)

updated_df = pd.DataFrame(updated_data, columns=['docid', 'sentenceindex', 'sentence', 'gene', 'site'])
updated_df.to_excel('/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/updated_for_html_excel.xlsx', index=False)
