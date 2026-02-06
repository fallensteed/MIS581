import pandas as pd
import os
import re

DATASET = r"../clean_data/hud_dataset.csv"
OUTPUT_FILE = r"../clean_data/melted_hud_dataset.csv"

def main():
    all_data = []
    
    try:
        df = pd.read_csv(DATASET)
        
        # Strip whitespace from all object columns
        for col in df.select_dtypes(['object']).columns:
            df[col] = df[col].str.strip()
        
        # Identify SAFMR columns for melting
        safmr_cols = [col for col in df.columns if col.startswith('SAFMR_')]
        
        # All other columns are ID variables
        id_vars = [col for col in df.columns if col not in safmr_cols]
        
        # Melt the dataframe
        df_long = pd.melt(df, id_vars=id_vars, value_vars=safmr_cols,
                          var_name='Size', value_name='Rate')
        
        # Clean the Size column to remove 'SAFMR_' prefix
        df_long['Size'] = df_long['Size'].str.replace('SAFMR_', '')
        
        # Create Total_Rate column (Rate + Utility_Cost)
        # Assuming Utility_Cost corresponds to the requested "State_Utilities"
        if 'Utility_Cost' in df_long.columns:
            df_long['Total_Rate'] = df_long['Rate'] + df_long['Utility_Cost']
        
        all_data.append(df_long)
        
        if all_data:
            final_df = pd.concat(all_data, ignore_index=True)
            final_df.to_csv(OUTPUT_FILE, index=False)
            print(f"Melted HUD dataset saved to {OUTPUT_FILE}")
        else:
            print("No data processed.")
    
    except Exception as e:
        print(f"Error processing HUD dataset: {e}")

if __name__ == "__main__":
    main()