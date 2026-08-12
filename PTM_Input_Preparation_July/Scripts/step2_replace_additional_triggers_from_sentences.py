import pandas as pd
import re

def replace_terms_from_mapping(sentence_file_path, mapping_file_path, output_file_path):
  
    sentences_df = pd.read_excel(sentence_file_path)
    mapping_df = pd.read_excel(mapping_file_path)
    

    mapping_df.sort_values(by='Trigger', key=lambda x: x.str.len(), ascending=False, inplace=True)
    

    triggers_patterns = []
    for trigger, replaced in zip(mapping_df['Trigger'], mapping_df['Replaced_String']):
        # Adjust the pattern to avoid variable-width look-behind
        pattern_str = r'(\b|[\s-]){}(\b|[\s-])'.format(re.escape(trigger))
        pattern = re.compile(pattern_str, re.IGNORECASE)
        triggers_patterns.append((pattern, replaced))
    

    def replace_triggers(sentence):
        original_sentence = sentence
        for pattern, replaced in triggers_patterns:
   
            sentence = pattern.sub(r'\1' + replaced + r'\2', sentence)

        was_replaced = "Yes" if sentence != original_sentence else "No"
        return sentence, was_replaced
    

    replacement_results = sentences_df['Sentence Text'].apply(replace_triggers)
    sentences_df['Sentence Text'] = replacement_results.str[0]
    sentences_df['Replaced'] = replacement_results.str[1]

    sentences_df.rename(columns={'Sentence Text': 'Sentence'}, inplace=True)

    # Add 'Label' column based on 'Relation_Type'
    sentences_df['Label'] = sentences_df['Relation Type'].apply(lambda x: 0 if str(x).strip() == 'PTM_Neg' else 1)

    sentences_df.to_excel(output_file_path, index=False)
    csv_output_path = output_file_path.replace('.xlsx', '.csv')
    sentences_df.to_csv(csv_output_path, index=False)


sentence_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Output/step1_old_phos_updated_protein_site.xlsx'  # Path to the Excel file with sentences
mapping_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Triggers/Trig_Replace_AMP.xlsx'  # Path to the Excel file with mapping
output_file_path = '/home/shovan/nlputils/EDG_framework/PTM_Input_Preparation_July/Output/Step2_Old_Phosphorylation.xlsx'  # Output path for the modified sentences

replace_terms_from_mapping(sentence_file_path, mapping_file_path, output_file_path)
