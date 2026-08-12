"""annotation_file.py

Turns the reviewed HTML back into data.

Parses the (ideally hand-checked) HTML annotation file back into structured spreadsheets: one plain-sentence table and one with [E]...[/E] entity markers. These are the model-ready instances from Section 3.2.1 -- once someone applies the PTM Modification/Group mapping and labels them, they become the training/testing CSVs the BERT model uses.

Expects: output_abstracts_with_sites_proteins.html (step 11), curated by hand.
Produces: extracted_entities.xlsx and extracted_entities_annotated.xlsx.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


from bs4 import BeautifulSoup
import pandas as pd
import re

# Load and parse the HTML file
file_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/output_abstracts_with_sites_proteins.html'
with open(file_path, 'r', encoding='utf-8') as file:
    soup = BeautifulSoup(file, 'html.parser')

# Initialize list to store the data
data = []

# Loop through each PMID section
for pmid_section in soup.find_all('h2'):
    pmid_text = pmid_section.get_text()
    if 'PMID' in pmid_text:
        current_pmid = pmid_text.split(': ')[1]  # Extract PMID number

        # Collect only paragraphs directly associated with the current PMID
        paragraphs = []
        next_tag = pmid_section.find_next_sibling()
        while next_tag and next_tag.name == 'p':  # Only collect until the next non-paragraph tag
            paragraphs.append(next_tag)
            next_tag = next_tag.find_next_sibling()

        # Process each paragraph for entities and no-entity cases
        for para in paragraphs:
            para_text = para.get_text(" ", strip=True)
            sent_index = int(para_text.split('.')[0])  # Extract sentence index
            sent_text = re.sub(r'^\s*\d+\.\s*', '', para_text)  # Sentence without annotation markup/index
            entities = para.find_all(['span'], style=True)  # Find all entities with inline styles (colored)
            
            # Initialize instance count and entity placeholders
            instance_count = 1
            entity_found = False  # Track if any entity is found in the sentence
            
            skip_next = False  # Flag to handle paired aliases
            for i, entity in enumerate(entities):
                if skip_next:
                    skip_next = False
                    continue
                
                entity_text = entity.get_text()  # Extract entity text
                color_style = entity['style']
                
                # Check if it's in the required color and handle aliases
                if 'color:red' in color_style or 'color:blue' in color_style:
                    # Check if the next item is in parentheses and combine
                    if i + 1 < len(entities) and entities[i + 1].get_text().startswith("("):
                        combined_entity = f"{entity_text} {entities[i + 1].get_text()}"
                        target_indices = {i, i + 1}
                        skip_next = True
                    else:
                        combined_entity = entity_text
                        target_indices = {i}

                    para_copy = BeautifulSoup(str(para), 'html.parser').p
                    for j, span in enumerate(para_copy.find_all('span')):
                        if j in target_indices:
                            span.replace_with(f"[E]{span.get_text()}[/E]")
                        else:
                            span.replace_with(span.get_text())
                    annotated_text = para_copy.get_text(" ", strip=True)
                    sent_text_annotated = re.sub(r'^\s*\d+\.\s*', '', annotated_text)
                    
                    # Populate the Site or Protein column based on the color
                    protein = combined_entity if 'color:red' in color_style else ''
                    site = combined_entity if 'color:blue' in color_style else ''
                    
                    # Add to data list with the appropriate column populated
                    data.append({
                        'PMID': current_pmid,
                        'Sent_Index': sent_index,
                        'Sent_Text': sent_text,
                        'Sent_Text_Annotated': sent_text_annotated,
                        'Entity': combined_entity,
                        'Protein': protein,
                        'Site': site,
                        'Instance_No': instance_count
                    })
                    instance_count += 1
                    entity_found = True  # Mark that this sentence has entities

            # If no entity was found, add a row with Instance set to 0
            if not entity_found:
                sent_text_annotated = sent_text
                data.append({
                    'PMID': current_pmid,
                    'Sent_Index': sent_index,
                    'Sent_Text': sent_text,
                    'Sent_Text_Annotated': sent_text_annotated,
                    'Entity': '',
                    'Protein': '',
                    'Site': '',
                    'Instance_No': 0
                })

# Convert data to DataFrame
df = pd.DataFrame(
    data,
    columns=[
        'PMID',
        'Sent_Index',
        'Sent_Text',
        'Sent_Text_Annotated',
        'Entity',
        'Protein',
        'Site',
        'Instance_No'
    ]
)

# Save DataFrame to Excel
plain_df = df.drop(columns=['Sent_Text_Annotated'])
annotated_df = df.drop(columns=['Sent_Text']).rename(
    columns={'Sent_Text_Annotated': 'Sent_Text'}
)

output_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/extracted_entities.xlsx'
plain_df.to_excel(output_path, index=False)

annotated_output_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/extracted_entities_annotated.xlsx'
annotated_df.to_excel(annotated_output_path, index=False)
