import pandas as pd
import os

INPUT_FILE = r"../grade_dep_size.csv"
OUTPUT_FILE = r"../clean_data/weighted_sizes.csv"

def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Error: {INPUT_FILE} not found.")
        print("Please check that the file exists in the Data directory.")
        return

    try:
        print(f"Reading from {INPUT_FILE}...")
        df = pd.read_csv(INPUT_FILE)
        
        # Group by 'size' and sum the 'weight' to get the total weight distribution per size
        # This tells us what % of the population falls into 1BR, 2BR, etc.
        weighted_sizes = df.groupby('size')['weight'].sum().reset_index()
        
        # Sort by size
        weighted_sizes = weighted_sizes.sort_values(by='size')
        
        # Calculate percentages
        total_weight = weighted_sizes['weight'].sum()
        weighted_sizes['percentage'] = (weighted_sizes['weight'] / total_weight) * 100
        
        print("\nWeighted List for Sizes:")
        print("-" * 40)
        print(weighted_sizes.to_string(index=False))
        print("-" * 40)
        print(f"Total Combined Weight: {total_weight:.4f}")

        # Ensure output directory exists
        os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
        weighted_sizes.to_csv(OUTPUT_FILE, index=False)
        print(f"\nSaved consolidated weights to {OUTPUT_FILE}")
        
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()
