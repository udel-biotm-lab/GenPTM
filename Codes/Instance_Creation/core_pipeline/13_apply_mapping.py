"""13_apply_mapping.py

Applies the Table 1 placeholder mapping.

Replaces PTM-specific trigger words in each sentence with the generic
MODIFICATION / GROUP / TRANSFERASE placeholders from Table 1 of the paper,
and replaces the tagged [E]...[/E] entity with PROTEIN or SITE depending on
which column it matches. This is the step described in Section 3.2.1 that
turns a raw annotated sentence into the generic form the BERT model is
trained on.

Expects: extracted_entities_annotated.xlsx (step 12) and a mapping table
from mapping_tables/ -- pick the one for the PTM you're processing (see
README.md for the list).
Produces: mapped_entities.xlsx, ready for the labeling pass in Section 4.1.

Note: file paths come from config.py, one level up. Edit that
file -- not this one -- to point the pipeline at your own data.
"""


import os
import sys
import pandas as pd
import re

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import config

# Load the annotated sentences and the mapping table for this PTM
sentence_file = config.EXTRACTED_ENTITIES_ANNOTATED_FILE
mapping_file = config.MAPPING_TABLE
output_file = config.MAPPED_ENTITIES_FILE

sentences_df = pd.read_excel(sentence_file)
mapping_df = pd.read_excel(mapping_file)

# Longest triggers first, so multi-word triggers win over their substrings
mapping_df = mapping_df.sort_values(by='Trigger', key=lambda s: s.str.len(), ascending=False)
trigger_patterns = [
    (re.compile(r'\b{}\b'.format(re.escape(trigger)), re.IGNORECASE), replaced)
    for trigger, replaced in zip(mapping_df['Trigger'], mapping_df['Replaced_String'])
]

def replace_trigger(sentence):
    original = sentence
    for pattern, replaced in trigger_patterns:
        sentence = pattern.sub(replaced, sentence)
    return sentence, "Yes" if sentence != original else "No"

def replace_entity(sentence, protein, site):
    match = re.search(r'\[E\](.*?)\[/E\]', sentence)
    if not match:
        return sentence, "No"
    entity_text = match.group(1).strip()
    if isinstance(protein, str) and entity_text.lower() == protein.strip().lower():
        return sentence.replace(match.group(0), "[E]PROTEIN[/E]"), "Yes"
    if isinstance(site, str) and entity_text.lower() == site.strip().lower():
        return sentence.replace(match.group(0), "[E]SITE[/E]"), "Yes"
    return sentence, "No"

trigger_statuses = []
entity_statuses = []
for i, row in sentences_df.iterrows():
    sent, trigger_status = replace_trigger(row['Sent_Text'])
    sent, entity_status = replace_entity(sent, row.get('Protein'), row.get('Site'))
    sentences_df.at[i, 'Sent_Text'] = sent
    trigger_statuses.append(trigger_status)
    entity_statuses.append(entity_status)

sentences_df['Trigger Replaced'] = trigger_statuses
sentences_df['Entity Replaced'] = entity_statuses

sentences_df.to_excel(output_file, index=False)
print(f"Mapped data saved to: {output_file}")
