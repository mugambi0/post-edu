#!/usr/bin/env python3
"""
Fetch all rows from column A with 'Liberty ID not found' comment
"""
import gspread
from oauth2client.service_account import ServiceAccountCredentials

SHEET_ID_DEFAULT = "1nnyR-gNVr620PY77CV3eVIkEafLD9vwK1L4HufQJYdg"

def main():
    # Authenticate with Google Sheets
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        "sele2025-94518f19ee42.json", scope
    )
    gc = gspread.authorize(creds)
    
    # Open the sheet
    spreadsheet = gc.open_by_key(SHEET_ID_DEFAULT)
    sheet = spreadsheet.worksheet("apply_liberty")
    
    # Get all values from column A (comment column)
    col_a = sheet.col_values(1)
    
    liberty_id_not_found_rows = []
    
    print("\n" + "="*80)
    print("FETCHING ROWS WITH 'Liberty ID not found' IN COLUMN A")
    print("="*80 + "\n")
    
    for row_num, cell_value in enumerate(col_a, start=1):
        if row_num == 1:  # Skip header
            continue
        
        # Check if this row has "Liberty ID not found" text
        if cell_value and "Liberty ID not found" in str(cell_value):
            liberty_id_not_found_rows.append({
                'row': row_num,
                'comment': cell_value
            })
    
    if liberty_id_not_found_rows:
        print(f"❌ Found {len(liberty_id_not_found_rows)} rows with 'Liberty ID not found':\n")
        
        for item in liberty_id_not_found_rows:
            print(f"Row {item['row']:4d}: {item['comment']}")
        
        print(f"\n{'='*80}\n")
        print(f"📋 SUMMARY:")
        print(f"   Total rows: {len(liberty_id_not_found_rows)}")
        print(f"   Row numbers: {[item['row'] for item in liberty_id_not_found_rows]}\n")
        
        # Show range for config
        row_numbers = [item['row'] for item in liberty_id_not_found_rows]
        min_row = min(row_numbers)
        max_row = max(row_numbers)
        print(f"📝 To retry these rows, set in config.txt:")
        print(f"   START_ROW={min_row}")
        print(f"   END_ROW={max_row}\n")
    else:
        print("✅ No rows found with 'Liberty ID not found' - all applications have IDs!\n")
    
    print("="*80 + "\n")

if __name__ == "__main__":
    main()
