import pandas as pd
import os
import re

DATA_DIR = r"../HUD"
OUTPUT_DIR = r"../clean_data"
UTILITY_DATA_FILE = r"../doxo/doxo_yearly_utilities.csv"
ZIP_CODE_DATA_FILE = r"../reference_data/USPS_ZIP_Code_Database.csv"
ZIP_CODE_DATA_FILE_2 = r"../reference_data/zip_code_database.csv"
MHA_ZIP_CODES_DATA_FILE = r"../reference_data/MHA_ZIP_Codes.csv"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "hud_dataset.csv")

TARGET_MAPPING = {
    # ZIP Code variations
    'zip_code': 'ZIP_Code',
    'zip code': 'ZIP_Code',
    'zip': 'ZIP_Code',
    'zcta': 'ZIP_Code',

    # Area Code variations
    'hud area code': 'Area_Code',
    'cbsasub20': 'Area_Code',
    
    # Area Name variations
    'hud metro fair market rent area name': 'Metro_FMR_Area_Name',
    'hud fair market rent area name': 'Metro_FMR_Area_Name',
    'area_name': 'Metro_FMR_Area_Name',
    'hud area name': 'Metro_FMR_Area_Name',
    'metro_name': 'Metro_FMR_Area_Name',
    'areaname20': 'Metro_FMR_Area_Name',
    
    # 1BR variations
    'safmr 1br': 'SAFMR_1BR',
    'safmr_1br': 'SAFMR_1BR',
    'br1_rent': 'SAFMR_1BR',
    'fmr1': 'SAFMR_1BR',
    
    # 2BR variations
    'safmr 2br': 'SAFMR_2BR',
    'safmr_2br': 'SAFMR_2BR',
    'br2_rent': 'SAFMR_2BR',
    'fmr2': 'SAFMR_2BR',
    
    # 3BR variations
    'safmr 3br': 'SAFMR_3BR',
    'safmr_3br': 'SAFMR_3BR',
    'br3_rent': 'SAFMR_3BR',
    'fmr3': 'SAFMR_3BR',
    
    # 4BR variations
    'safmr 4br': 'SAFMR_4BR',
    'safmr_4br': 'SAFMR_4BR',
    'br4_rent': 'SAFMR_4BR',
    'fmr4': 'SAFMR_4BR',
}

FINAL_COLS = [
    'Year',
    'ZIP_Code',
    'Area_Code',
    'Metro_FMR_Area_Name', 
    'SAFMR_1BR', 
    'SAFMR_2BR', 
    'SAFMR_3BR', 
    'SAFMR_4BR'
]

def extract_year(filename):
    match = re.search(r'(\d{4})', filename)
    if match:
        return int(match.group(1))
    return None

def clean_column_name(col):
    col = str(col).lower()
    col = col.replace('\n', ' ')
    col = re.sub(r'\s+', ' ', col).strip()
    return col

def normalize_name(name):
    if not isinstance(name, str):
        return ""
    name = name.lower()
    name = name.replace("msa", "")
    name = name.replace("hud metro fmr area", "")
    name = name.replace("hud fair market rent area", "")
    name = name.replace("metro fmr area", "")
    name = re.sub(r'[^\w\s]', '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name

def process_file(filepath, year):
    try:
        df = pd.read_excel(filepath)
        current_cols = list(df.columns)
        rename_map = {}
        
        for c in current_cols:
            clean_c = clean_column_name(c)
            if clean_c in TARGET_MAPPING:
                rename_map[c] = TARGET_MAPPING[clean_c]
                
        df.rename(columns=rename_map, inplace=True)

        required = [c for c in FINAL_COLS if c != 'Year']
        available = [c for c in required if c in df.columns]
        
        if len(available) < len(required):
            missing = [c for c in required if c not in df.columns]
            msg = f"  Warning: Missing columns in {year}. Missing: {missing}\n  Available: {list(df.columns)}"
            print(msg)
        
        subset = df[available].copy()
        subset['Year'] = year

        metro_codes = find_metros(subset)
        subset = subset[subset['Area_Code'].isin(metro_codes)]
        
        return subset
    
    except Exception as e:
        msg = f"  Error processing file: {e}"
        print(msg)
        return None
    
def find_metros(hud_df):
    try:
        # load target zips if not cached
        if not hasattr(find_metros, 'target_zips'):
             # Read MHA ZIP codes
             mha_zips_df = pd.read_csv(MHA_ZIP_CODES_DATA_FILE, dtype={'ZIP_Code': str})
             if 'ZIP_Code' in mha_zips_df.columns:
                 # Clean and standardize MHA Zips
                 find_metros.target_zips = mha_zips_df['ZIP_Code'].astype(str).str.strip().apply(lambda x: x.zfill(5)).unique()
                 print(f"Loaded and Cached {len(find_metros.target_zips)} unique MHA ZIP codes.")
             else:
                 print("Warning: ZIP_Code column not found in MHA ZIP Codes file.")
                 find_metros.target_zips = []
        
        target_zips = find_metros.target_zips
        
        if len(target_zips) == 0:
            return []

        # Ensure HUD dataframe columns exist
        if 'ZIP_Code' not in hud_df.columns or 'Area_Code' not in hud_df.columns:
            print("Warning: HUD DataFrame missing 'ZIP_Code' or 'Area_Code' columns.")
            return []

        # Convert HUD ZIPs to string for comparison and standardize padding
        hud_df['ZIP_Code'] = (hud_df['ZIP_Code'].astype(str)
                              .str.strip()
                              .str.replace(r'\.0$', '', regex=True)
                              .apply(lambda x: x.zfill(5)))

        # Filter HUD data for rows matching our target ZIPs
        matched_rows = hud_df[hud_df['ZIP_Code'].isin(target_zips)]

        # Extract unique Metro Area Codes
        metro_codes = matched_rows['Area_Code'].dropna().unique().tolist()
        
        return metro_codes

    except Exception as e:
        print(f"Error in find_metros: {e}")
        return []
    
def main():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
    
    all_files = [f for f in os.listdir(DATA_DIR) if f.endswith('.xlsx')]
    combined_data = []

    for file in all_files:
        filepath = os.path.join(DATA_DIR, file)
        year = extract_year(file)
        if year:
            file_data = process_file(filepath, year)
            if file_data is not None and not file_data.empty:
                combined_data.append(file_data)
        else:
            print(f"Year not found in filename: {file}")

    if combined_data:
        final_df = pd.concat(combined_data, ignore_index=True)

        if os.path.exists(ZIP_CODE_DATA_FILE):
            try:
                # Load ZIP database, selecting only necessary columns
                zip_df = pd.read_csv(ZIP_CODE_DATA_FILE, usecols=['zip', 'state_id'], dtype={'zip': str})
                
                # Standardize ZIP column for merging
                zip_df['zip'] = zip_df['zip'].str.strip()
                zip_df['zip'] = zip_df['zip'].str.zfill(5)
                final_df['ZIP_Code'] = final_df['ZIP_Code'].str.zfill(5)
                
                # Merge to get State_ID
                final_df = final_df.merge(zip_df, left_on='ZIP_Code', right_on='zip', how='left')
                
                # Rename state_id to State_ID and drop extra zip column
                final_df.rename(columns={'state_id': 'State_ID'}, inplace=True)
                final_df.drop(columns=['zip'], inplace=True)
                
                # --- Fill missing State IDs using closest lower ZIP code ---
                missing_mask = final_df['State_ID'].isna()
                if missing_mask.any():
                    print(f"Found {missing_mask.sum()} records with missing State_ID. Searching for nearest lower ZIP...")
                    
                    # Prepare sorted list of valid ZIPs and corresponding states
                    zip_df['zip_int'] = pd.to_numeric(zip_df['zip'], errors='coerce')
                    valid_zips = zip_df.dropna(subset=['zip_int', 'state_id']).sort_values('zip_int')
                    
                    sorted_zip_vals = valid_zips['zip_int'].values
                    sorted_state_vals = valid_zips['state_id'].values
                    
                    import bisect
                    
                    def find_nearest_lower(z_val):
                        if pd.isna(z_val): return None
                        # bisect returns insertion point. idx-1 is the valid zip <= z_val 
                        # Since z_val is missing, it's strictly < z_val
                        idx = bisect.bisect_left(sorted_zip_vals, z_val)
                        if idx > 0:
                            return sorted_state_vals[idx - 1]
                        return None
                    
                    # Apply logic
                    missing_rows = final_df.loc[missing_mask].copy()
                    missing_rows['ZIP_Int'] = pd.to_numeric(missing_rows['ZIP_Code'], errors='coerce')
                    missing_rows['New_State_ID'] = missing_rows['ZIP_Int'].apply(find_nearest_lower)
                    
                    # Update main DataFrame
                    final_df.loc[missing_mask, 'State_ID'] = missing_rows['New_State_ID']
                    
                    print(f"Filled missing State IDs. Remaining missing: {final_df['State_ID'].isna().sum()}")
                # -----------------------------------------------------

                print("Merged with valid state IDs.")
                
            except Exception as e:
                print(f"Error merging state IDs: {e}")
        else:
            print(f"Warning: ZIP Code database not found at {ZIP_CODE_DATA_FILE}")

         # Step 4: Add Latitude and Longitude based on ZIP match using ZIP_CODE_DATA_FILE_2
        if 'ZIP_Code' in final_df.columns and os.path.exists(ZIP_CODE_DATA_FILE_2):
            try:
                geo_df = pd.read_csv(ZIP_CODE_DATA_FILE_2, dtype={'zip': str})
                geo_df['zip'] = geo_df['zip'].str.zfill(5)
                final_df['ZIP_Code'] = final_df['ZIP_Code'].str.zfill(5)
                
                # Attempt to locate latitude and longitude columns
                lat_col = 'latitude' if 'latitude' in geo_df.columns else 'lat'
                lng_col = 'longitude' if 'longitude' in geo_df.columns else 'lng'

                if lat_col in geo_df.columns and lng_col in geo_df.columns:
                    # Select only needed columns and remove duplicate zips to prevent row explosion
                    geo_subset = geo_df[['zip', lat_col, lng_col]].drop_duplicates(subset=['zip'])
                    
                    final_df = final_df.merge(geo_subset, left_on='ZIP_Code', right_on='zip', how='left')
                    final_df.drop(columns=['zip'], inplace=True)
                    
                    # Standardize column names if needed
                    if lat_col != 'latitude':
                        final_df.rename(columns={lat_col: 'latitude'}, inplace=True)
                    if lng_col != 'longitude':
                        final_df.rename(columns={lng_col: 'longitude'}, inplace=True)
                    
                    print(f"Added Latitude and Longitude data.")
                else:
                    print("Latitude/Longitude columns not found in ZIP database.")

            except Exception as e:
                print(f"Error merging latitude/longitude data: {e}")

        # Merge with Utility Data
        if 'State_ID' in final_df.columns:
            if os.path.exists(UTILITY_DATA_FILE):
                try:
                    utility_df = pd.read_csv(UTILITY_DATA_FILE)
                    
                    # Ensure matching types for merge keys
                    final_df['Year'] = pd.to_numeric(final_df['Year'], errors='coerce')
                    utility_df['Year'] = pd.to_numeric(utility_df['Year'], errors='coerce')
                    
                    # Merge
                    final_df = final_df.merge(utility_df, on=['State_ID', 'Year'], how='left')
                    print("Merged with Utility Data.")
                except Exception as e:
                    print(f"Error merging utility data: {e}")
            else:
                print(f"Warning: Utility data file not found at {UTILITY_DATA_FILE}")
        else:
            print("Skipping utility merge: State_ID not present in dataframe.")

        final_df.to_csv(OUTPUT_FILE, index=False)
        print(f"Combined data saved to {OUTPUT_FILE}")
    else:
        print("No data to save.")

if __name__ == "__main__":
    main()
