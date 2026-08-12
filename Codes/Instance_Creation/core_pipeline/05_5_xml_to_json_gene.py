"""5_xml_to_json_gene.py

Pulls out protein/gene mentions.

Parses the BioC-XML annotations PubTator3 returns for protein/gene names into JSON, keeping each mention's sentence-level offsets. PubTator3 is the NER tool the paper reports at 84.63% F1 for protein recognition.

Expects: BioC-XML files from step 1 (the protein-annotation channel).
Produces: gene_annotations.json.

Note: paths in this script still point at the original author's
machine. Check the CONFIG block near the top before running --
see the stage README for the expected directory layout.
"""


import os
import json
import xml.etree.ElementTree as ET
import pandas as pd
import re

base_dir = os.path.dirname(os.path.abspath(__file__))
input_dir = os.path.join(base_dir, '../biocxml_Sumo_Annot')

def get_sentence(text, start_offset, end_offset):
    """
    Extract the sentence containing the entity based on start and end offsets.
    Ensure 'i.e.', 'e.g.', and similar abbreviations do not terminate a sentence.
    Also ensure periods are followed by a space to be considered as sentence boundaries.
    """
    sentence_endings = re.compile(r'\b(?:i\.e|e\.g|etc)\.', re.IGNORECASE)

    # Find the last period before the start_offset, but ignore abbreviations and ensure space after period.
    sentence_start = text.rfind('. ', 0, start_offset)
    while sentence_start != -1:
        if sentence_endings.search(text, sentence_start - 5, sentence_start + 3):
            sentence_start = text.rfind('. ', 0, sentence_start - 1)
        else:
            break
    sentence_start = sentence_start + 2 if sentence_start != -1 else 0

    # Find the next period after the end_offset, but ignore abbreviations and ensure space after period.
    sentence_end = text.find('. ', end_offset)
    while sentence_end != -1:
        if sentence_endings.search(text, sentence_end - 5, sentence_end + 3):
            sentence_end = text.find('. ', sentence_end + 1)
        else:
            break
    sentence_end = sentence_end + 1 if sentence_end != -1 else len(text)

    return text[sentence_start:sentence_end].strip()

annotations_data = []

# Step 1: Process PubTator XML files
for filename in os.listdir(input_dir):
    if filename.endswith('.xml'):
        file_path = os.path.join(input_dir, filename)
        
        # Parse the XML file
        tree = ET.parse(file_path)
        root = tree.getroot()
        
        # Initialize variables to store the title and abstract text
        title_text = ""
        abstract_text = ""
        
        # Extract the PMID
        pmid_elem = root.find('.//document/id')
        pmid = pmid_elem.text if pmid_elem is not None else "Unknown_PMID"
        
        # Extract title and abstract text
        for passage in root.findall('.//passage'):
            passage_type_elem = passage.find('infon[@key="type"]')
            passage_type = passage_type_elem.text if passage_type_elem is not None else ""
            if passage_type == 'title':
                title_text = passage.find('text').text if passage.find('text') is not None else ""
            elif passage_type == 'abstract':
                abstract_text = passage.find('text').text if passage.find('text') is not None else ""
        
        # Concatenate the title and abstract text
        concatenated_text = title_text + " " + abstract_text
        # Extract annotation information
        for annotation in root.findall('.//annotation'):
            entity = annotation.find('text').text if annotation.find('text') is not None else ""
            entity_type_elem = annotation.find('infon[@key="type"]')
            entity_type = entity_type_elem.text if entity_type_elem is not None else ""
            identifier_elem = annotation.find('infon[@key="identifier"]')
            identifier = identifier_elem.text if identifier_elem is not None else ""
            location_elem = annotation.find('location')
            start_offset = int(location_elem.get('offset')) if location_elem is not None else ""
            end_offset = start_offset + len(entity) if start_offset != "" else ""
            
            if entity_type.lower() in ['gene']:
                sentence = get_sentence(concatenated_text, start_offset, end_offset)
                annotations_data.append({
                    'docId': pmid,
                    "entityType": "Gene",
                    "charStart": start_offset,
                    "charEnd": end_offset,
                    "sentence": sentence,
                    "entityText": entity,
                    "source": "Pubtator"
                })

# Directory containing XML files
#input_dir = '/home/shovan/nlputils/EDG_framework/Site_detector/biocxml_pubtator_test'
# Extract Gene annotations
#gene_annotations = extract_gene_annotations(xml_directory)

# Save the Gene annotations to a JSON file
output_json_file = os.path.join(base_dir, '../Outputs/gene_annotations.json')
with open(output_json_file, 'w') as file:
    json.dump(annotations_data, file, indent=4)

print(f"Gene annotations have been extracted and saved to {output_json_file} successfully.")
