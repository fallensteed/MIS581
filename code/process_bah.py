import pandas as pd
import os
import re

DATA_DIR = r"../BAH"
OUTPUT_DIR = r"../clean_data"
ZIP_CODES_1 = r"../reference_data/USPS_ZIP_Code_Database.csv"
ZIP_CODES_2 = r"../reference_data/MHA_ZIP_Codes.csv"
ZIP_CODES_3 = r"../reference_data/zip_code_database.csv"
SIZE_DATASET = r"../reference_data/grade_dep_size.csv"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "bah_dataset.csv")

def extract_year(filename):
    match = re.search(r'(\d{4})', filename)
    if match:
        return int(match.group(1))
    return None

def process_file(filepath, year):
    all_data = []
    
    try:
        xls = pd.ExcelFile(filepath)
        for sheet in xls.sheet_names:
            sheet_lower = sheet.lower()
            if "with" in sheet_lower and "without" not in sheet_lower:
                status = "with_dependents"
            elif "without" in sheet_lower or "w-o" in sheet_lower:
                status = "without_dependents"
            else:
                continue
            
            df = pd.read_excel(filepath, sheet_name=sheet, header=1)
            
            cols = list(df.columns)
            if len(cols) > 1 and 'MHA_Name' not in cols:
                 df.rename(columns={cols[1]: 'MHA_Name'}, inplace=True)
            elif 'MHA_NAME' in cols:
                df.rename(columns={'MHA_NAME': 'MHA_Name'}, inplace=True)
            
            # Strip whitespace from all object columns
            for col in df.select_dtypes(['object']).columns:
                df[col] = df[col].str.strip()
                
            if 'MHA' in df.columns:
                 df = df.dropna(subset=['MHA'])
                 df = df[~df['MHA'].astype(str).str.startswith('ZZ')]
            
            df['Year'] = year
            df['Dependent_Status'] = status
            
            id_vars_candidates = ['Year', 'Dependent_Status', 'MHA', 'MHA_Name']
            id_vars = [c for c in id_vars_candidates if c in df.columns]
            
            value_vars = [c for c in df.columns if c not in id_vars]
            
            df_long = pd.melt(df, id_vars=id_vars, value_vars=value_vars,
                              var_name='Rank', value_name='BAH_Rate')
            
            all_data.append(df_long)
    
    except Exception as e:
        print(f"Error processing file {filepath}: {e}")
    
    if all_data:
        return pd.concat(all_data, ignore_index=True)
    else:
        return pd.DataFrame()
    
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
            if not file_data.empty:
                combined_data.append(file_data)
        else:
            print(f"Year not found in filename: {file}")

    if combined_data:
        final_df = pd.concat(combined_data, ignore_index=True)

        # Logic to map ZIP codes: 1) Extract from USPS DB via name match, 2) Fallback to MHA_ZIP_Codes.csv
        mha_list = final_df[['MHA', 'MHA_Name']].drop_duplicates()
        mha_zip_map = []
        mapped_mhas = set()

        # Step 1: Try USPS Database Match
        if os.path.exists(ZIP_CODES_3):
            try:
                print("Processing USPS database matches...")
                zips_df = pd.read_csv(ZIP_CODES_3, dtype={'zip': str})
                zips_df['zip'] = zips_df['zip'].str.zfill(5)
                zips_df['city'] = zips_df['city'].str.strip().str.upper()
                zips_df['state_id'] = zips_df['state_id'].str.strip().str.upper()
                
                for _, row in mha_list.iterrows():
                    mha_code = row['MHA']
                    mha_name = str(row['MHA_Name']).upper()
                    
                    # Expect "CITY, ST" format
                    parts = mha_name.rsplit(',', 1)
                    if len(parts) == 2:
                        city_part = parts[0].strip()
                        state_val = parts[1].strip()
                        
                        # Split on common delimiters / or -
                        search_cities = [c.strip() for c in re.split(r'[/-]', city_part)]
                        state_zips = zips_df[zips_df['state_id'] == state_val]
                        
                        matched_for_this_mha = False
                        for city in search_cities:
                            if not city: continue
                            # Exact match
                            matches = state_zips[state_zips['city'] == city]
                            # Partial match if exact fails (e.g. KETCHIKAN matches KETCHIKAN)
                            if matches.empty:
                                matches = state_zips[state_zips['city'].str.contains(city, regex=False, na=False)]
                            
                            if not matches.empty:
                                # Take only the first ZIP code to single-thread the data (avoid row duplication)
                                first_zip = matches['zip'].iloc[0]
                                mha_zip_map.append({'MHA': mha_code, 'ZIP_Code': first_zip})
                                matched_for_this_mha = True
                                break
                        
                        if matched_for_this_mha:
                            mapped_mhas.add(mha_code)
            except Exception as e:
                print(f"Error processing ZIP database: {e}")
        else:
             print(f"ZIP DB not found at {ZIP_CODES_3}")
        
        # Step 2: Fill in blanks with MHA_ZIP_Codes.csv (ZIP_CODES_2)
        if os.path.exists(ZIP_CODES_2):
            try:
                fallback_df = pd.read_csv(ZIP_CODES_2, dtype={'ZIP_Code': str})
                # Check column name (usually MHA_Code)
                mha_col = 'MHA_Code' if 'MHA_Code' in fallback_df.columns else 'MHA'
                
                fallback_count = 0
                for _, row in fallback_df.iterrows():
                    m_code = row[mha_col]
                    if m_code not in mapped_mhas:
                        mha_zip_map.append({'MHA': m_code, 'ZIP_Code': row['ZIP_Code']})
                        # Mark as mapped so we don't duplicate if fallback has multiple entries for same MHA
                        # (though fallback seems to be 1:1, this is safe)
                        mapped_mhas.add(m_code)
                        fallback_count += 1
                print(f"Used fallback ZIPs for {fallback_count} MHAs.")
            except Exception as e:
                print(f"Error merging fallback ZIP codes: {e}")
        else:
            print(f"Warning: ZIP Codes file not found at {ZIP_CODES_2}")

        # Step 3: Merge constructed map to final_df
        if mha_zip_map:
            zip_mapping_df = pd.DataFrame(mha_zip_map).drop_duplicates()
            # Left join to ensure we don't lose BAH data for unmapped MHAs
            final_df = final_df.merge(zip_mapping_df, on='MHA', how='left')
            print(f"Merged {len(zip_mapping_df)} total ZIP associations.")
        else:
            print("No ZIP code mappings generated.")


        # Step 4: Add Latitude and Longitude based on ZIP match using ZIP_CODES_3
        if 'ZIP_Code' in final_df.columns and os.path.exists(ZIP_CODES_3):
            try:
                geo_df = pd.read_csv(ZIP_CODES_3, dtype={'zip': str})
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

        if os.path.exists(SIZE_DATASET):
            try:
                size_df = pd.read_csv(SIZE_DATASET)
                final_df = final_df.merge(size_df, left_on=['Rank', 'Dependent_Status'], right_on=['grade', 'dep'], how='left')
                final_df.drop(columns=['grade', 'dep'], inplace=True)
                final_df.rename(columns={'size': 'Size'}, inplace=True)
                print("Merged with Size dataset successfully.")
            except Exception as e:
                print(f"Error merging Size dataset: {e}")
        else:
            print(f"Warning: Size dataset file not found at {SIZE_DATASET}")

        final_df.to_csv(OUTPUT_FILE, index=False)
        print(f"Combined data saved to {OUTPUT_FILE}")
    else:
        print("No data to save.")

if __name__ == "__main__":
    main()
