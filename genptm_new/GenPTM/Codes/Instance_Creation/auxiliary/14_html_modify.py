"""14_html_modify.py

A different HTML-to-Excel parser for the annotation review file, using BeautifulSoup directly. Superseded by annotation_file.py.

Not part of the main pipeline (run_pipeline.sh doesn't call this).
Kept for reference -- see the stage README for why.
"""


from bs4 import BeautifulSoup
import pandas as pd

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
            sent_index = int(para.get_text().split('.')[0])  # Extract sentence index
            entities = para.find_all(['span'], style=True)  # Find all entities with inline styles (colored)
            
            # Initialize instance count and entity placeholders
            instance_count = 1
            protein, site = None, None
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
                        skip_next = True
                    else:
                        combined_entity = entity_text
                    
                    # Determine if it's a Protein or Site based on color
                    if 'color:red' in color_style:
                        protein = combined_entity
                    elif 'color:blue' in color_style:
                        site = combined_entity
                    
                    # Add to data list with Protein or Site populated as appropriate
                    data.append({
                        'PMID': current_pmid,
                        'Sent_Index': sent_index,
                        'Entity': combined_entity,
                        'Protein': protein if protein else '',
                        'Site': site if site else '',
                        'Instance': instance_count
                    })
                    instance_count += 1
                    entity_found = True  # Mark that this sentence has entities

            # If no entity was found, add a row with Instance set to 0
            if not entity_found:
                data.append({
                    'PMID': current_pmid,
                    'Sent_Index': sent_index,
                    'Entity': '',
                    'Protein': '',
                    'Site': '',
                    'Instance': 0
                })

# Convert data to DataFrame
df = pd.DataFrame(data, columns=['PMID', 'Sent_Index', 'Entity', 'Protein', 'Site', 'Instance'])

# Save DataFrame to Excel
output_path = '/home/shovan/nlputils/EDG_framework/Annotators_Data/Outputs/extracted_entities.xlsx'
df.to_excel(output_path, index=False)

output_path
