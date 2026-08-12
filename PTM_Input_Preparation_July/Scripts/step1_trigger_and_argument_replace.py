import pandas as pd
import re 

def replace_triggers_and_arguments(sentence_file_path, mapping_file_path, output_file_path):
   
    sentences_df = pd.read_excel(sentence_file_path)
    mapping_df = pd.read_excel(mapping_file_path)
    
   
    mapping_dict = pd.Series(mapping_df.Replaced_String.values, index=mapping_df.Trigger.str.lower()).to_dict()
    
   
    def replace_trigger_in_sentence(sentence, trigger, mapping_dict):
        if not isinstance(trigger, str):
            return sentence, "No"

        trigger_lower = trigger.lower()
        for original_trigger, replaced_string in mapping_dict.items():
            if trigger_lower == original_trigger:
                return sentence.replace(f'[PTM]{trigger}[/PTM]', replaced_string), "Yes"
        return sentence, "No"

    
   
    def replace_argument_based_on_type(sentence, argument_type):
        if not isinstance(argument_type, str):
            return sentence, "No"

        replacement_text = None
        if argument_type in ["Gene", "NP"]:
            replacement_text = "[E]PROTEIN[/E]"
        elif argument_type == "SpecificSite":
            replacement_text = "[E]SITE[/E]"

        if replacement_text and re.search(r'\[E\].*?\[/E\]', sentence):
            return re.sub(r'\[E\].*?\[/E\]', replacement_text, sentence), "Yes"
        else:
            return sentence, "No"

    
    
    trigger_replacement_statuses = []
    argument_replacement_statuses = []

    for index, row in sentences_df.iterrows():
        
        modified_sentence, trigger_replaced_status = replace_trigger_in_sentence(row['Sentence Text'], row['Trigger'], mapping_dict)
        
        
        modified_sentence, argument_replaced_status = replace_argument_based_on_type(modified_sentence, row['Argument_Type'])


       
        sentences_df.at[index, 'Sentence Text'] = modified_sentence
        

        trigger_replacement_statuses.append(trigger_replaced_status)
        argument_replacement_statuses.append(argument_replaced_status)
    
    
    sentences_df['Trigger Replaced'] = trigger_replacement_statuses
    sentences_df['Argument Replaced'] = argument_replacement_statuses

    # Remove all [PTM] and [/PTM] tags from the final Sentence Text column
    sentences_df['Sentence Text'] = sentences_df['Sentence Text'].str.replace(r'\[\/?PTM\]', '', regex=True)


    sentences_df.to_excel(output_file_path, index=False)


sentence_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Input/Biogrid_Sumo.xlsx'
mapping_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Triggers/sumo_trigger_without_ligase.xlsx'
output_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Output/step1_sumo_old_without_transferase.xlsx'

replace_triggers_and_arguments(sentence_file_path, mapping_file_path, output_file_path)
