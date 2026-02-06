import pandas as pd
from scipy import stats
import numpy as np

# Load Data
bah_path = r'C:\Users\scott\OneDrive\CSUGlobal\MIS581 - Capstone\Data\clean_data\bah_dataset.csv'
hud_path = r'C:\Users\scott\OneDrive\CSUGlobal\MIS581 - Capstone\Data\clean_data\melted_hud_dataset.csv'

print("Loading data...")
bah_df = pd.read_csv(bah_path)
hud_df = pd.read_csv(hud_path)

# Ensure ZIP codes are strings with leading zeros
bah_df['ZIP_Code'] = bah_df['ZIP_Code'].astype(str).str.zfill(5)
hud_df['ZIP_Code'] = hud_df['ZIP_Code'].astype(str).str.zfill(5)

# Filter datasets for 2025
bah_2025 = bah_df[bah_df['Year'] == 2025].dropna().copy()
hud_2025 = hud_df[hud_df['Year'] == 2025].dropna().copy()
bah_2025['Source'] = 'BAH'
hud_2025['Source'] = 'HUD'
bah_2025 = bah_2025.rename(columns={'BAH_Rate': 'Rate_Value'})
hud_2025 = hud_2025.rename(columns={'Total_Rate': 'Rate_Value'})

# Merge to create bridge_df
bridge_df = pd.merge(
    bah_2025[['ZIP_Code', 'MHA']].drop_duplicates(), 
    hud_2025[['ZIP_Code', 'Area_Code']].drop_duplicates(), 
    on='ZIP_Code',
    how='inner',
    validate='many_to_many'
).drop_duplicates(subset=['MHA', 'Area_Code'])

# Create linked DFs
bah_linked_df = pd.merge(
    bah_2025,
    bridge_df[['MHA', 'Area_Code']],
    on="MHA",
    how='left',
    validate='many_to_many'
)

hud_linked_df = pd.merge(
    hud_2025,
    bridge_df[['MHA', 'Area_Code']],
    on="Area_Code",
    how='left',
    validate='many_to_many'
)

common_cols = ['ZIP_Code', 'MHA', 'Area_Code', 'Rate_Value', 'Source', 'Size']
combined_df = pd.concat([bah_linked_df[common_cols], hud_linked_df[common_cols]])

print("Generating zip_results_df...")
zip_results = []

for mha in combined_df['MHA'].unique():
    mha_data_1 = combined_df[combined_df['MHA'] == mha]
    
    if mha_data_1['Source'].nunique() < 2:
        continue

    for zip_code in mha_data_1['ZIP_Code'].unique():
        zip_data = mha_data_1[(mha_data_1['ZIP_Code'] == zip_code) & (mha_data_1['Source'] == 'HUD')]
        bah_vals = mha_data_1[mha_data_1['Source'] == 'BAH']['Rate_Value']
        hud_vals = zip_data[zip_data['Source'] == 'HUD']['Rate_Value']
        
        if hud_vals.empty or bah_vals.empty:
             continue
             
        mean_bah = bah_vals.mean()
        mean_hud = hud_vals.mean()
        
        if mean_hud == 0:
            difference = 0 # Handle div by zero if necessary
        else:
            difference = (mean_bah - mean_hud)/mean_hud

        if (difference <= 0.05 and difference >= -0.05):
            higher = 'NS'
        elif mean_bah > mean_hud:
            higher = 'BAH'
        else:
            higher = 'HUD'

        zip_results.append({
            'mha': mha,
            'zip_code': zip_code,
            'mean_bah': mean_bah,
            'mean_hud': mean_hud,
            'difference': difference,
            'higher': higher
        })

zip_results_df = pd.DataFrame(zip_results)

print("Running new analysis...")
# --- NEW ANALYSIS CODE ---
mha_hud_diff_list = []

for mha in zip_results_df['mha'].unique():
    mha_data = zip_results_df[zip_results_df['mha'] == mha].copy()
    mha_data = mha_data.dropna(subset=['mean_hud'])
    
    if mha_data.empty:
        continue

    # Sort by HUD mean descending
    mha_data_sorted = mha_data.sort_values(by='mean_hud', ascending=False)
    
    highest_row = mha_data_sorted.iloc[0]
    lowest_row = mha_data_sorted.iloc[-1]
    
    highest_zip = highest_row['zip_code']
    lowest_zip = lowest_row['zip_code']
    highest_mean_hud = highest_row['mean_hud']
    lowest_mean_hud = lowest_row['mean_hud']
    
    if lowest_mean_hud == 0:
        pct_diff = 0.0
    else:
        pct_diff = (highest_mean_hud - lowest_mean_hud) / lowest_mean_hud
        
    mha_hud_diff_list.append({
        'MHA': mha,
        'Highest ZIP Code': highest_zip,
        'Lowest ZIP Code': lowest_zip,
        'Highest Mean HUD': highest_mean_hud,
        'Lowest Mean HUD': lowest_mean_hud,
        'Percent Difference': pct_diff
    })

mha_hud_diff_df = pd.DataFrame(mha_hud_diff_list)
print("\nAnalysis Result (Head):")
print(mha_hud_diff_df.head(10))
print(f"\nTotal Rows: {len(mha_hud_diff_df)}")

# Sanity check
if not mha_hud_diff_df.empty:
    sample = mha_hud_diff_df.iloc[0]
    print("\nSample Row:")
    print(sample)
    # Check calc
    calc_check = (sample['Highest Mean HUD'] - sample['Lowest Mean HUD']) / sample['Lowest Mean HUD']
    print(f"Calculation Check: {calc_check} == {sample['Percent Difference']}")
