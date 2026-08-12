import pandas as pd
import re

def replace_triggers_and_arguments(sentence_file_path, mapping_file_path, output_file_path):
    sentences_df = pd.read_excel(sentence_file_path)
    mapping_df = pd.read_excel(mapping_file_path)

    # Create a lowercase trigger to replacement mapping
    mapping_dict = pd.Series(mapping_df.Replaced_String.values, index=mapping_df.Trigger.str.lower()).to_dict()

    def replace_trigger_in_sentence(sentence, trigger, mapping_dict):
        if not isinstance(trigger, str):
            return sentence, "No"

        trigger_lower = trigger.lower()
        for original_trigger, replaced_string in mapping_dict.items():
            if trigger_lower == original_trigger:
                return sentence.replace(f'[PTM]{trigger}[/PTM]', replaced_string), "Yes"
        return sentence, "No"

    def replace_argument_using_protein_site(sentence, protein, site):
        match = re.search(r'\[E\](.*?)\[/E\]', sentence)
        if not match:
            return sentence, "No"
        
        argument = match.group(1).strip()

        if isinstance(protein, str) and argument == protein.strip():
            replacement_text = "[E]PROTEIN[/E]"
        elif isinstance(site, str) and argument == site.strip():
            replacement_text = "[E]SITE[/E]"
        else:
            return sentence, "No"

        return re.sub(r'\[E\].*?\[/E\]', replacement_text, sentence), "Yes"

    trigger_replacement_statuses = []
    argument_replacement_statuses = []

    for index, row in sentences_df.iterrows():
        sentence = row['Sentence Text']
        trigger = row['Trigger']
        protein = row.get('Protein', '')
        site = row.get('Site', '')

        # Trigger replacement
        modified_sentence, trigger_status = replace_trigger_in_sentence(sentence, trigger, mapping_dict)

        # Argument replacement using Protein/Site columns
        modified_sentence, argument_status = replace_argument_using_protein_site(modified_sentence, protein, site)

        # Save results
        sentences_df.at[index, 'Sentence Text'] = modified_sentence
        trigger_replacement_statuses.append(trigger_status)
        argument_replacement_statuses.append(argument_status)

    sentences_df['Trigger Replaced'] = trigger_replacement_statuses
    sentences_df['Argument Replaced'] = argument_replacement_statuses

    # Clean up any remaining PTM tags
    sentences_df['Sentence Text'] = sentences_df['Sentence Text'].str.replace(r'\[\/?PTM\]', '', regex=True)

    sentences_df.to_excel(output_file_path, index=False)

# Example usage
sentence_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Input/phos_Apr26_iprolink_data.xlsx'
mapping_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Triggers/Trig_Phos_without_trans.xlsx'
output_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Output/step1_old_phos_updated_protein_site.xlsx'

replace_triggers_and_arguments(sentence_file_path, mapping_file_path, output_file_path)
