#!/usr/bin/env python3
"""
Find rows with specific comment timestamps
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
    
    # Target comments to search for
    target_timestamps = [
        "2026-02-06 05:15:25",
        "2026-02-06 05:26:59"
    ]
    
    matching_rows = []
    
    print("\n" + "="*80)
    print("SEARCHING FOR ROWS WITH SPECIFIC TIMESTAMPS")
    print("="*80 + "\n")
    
    for row_num, cell_value in enumerate(col_a, start=1):
        if row_num == 1:  # Skip header
            continue
        
        # Check if this row has any of the target timestamps
        for timestamp in target_timestamps:
            if cell_value and timestamp in str(cell_value):
                matching_rows.append({
                    'row': row_num,
                    'comment': cell_value,
                    'timestamp': timestamp
                })
                break
    
    if matching_rows:
        print(f"✅ Found {len(matching_rows)} matching rows:\n")
        
        for item in matching_rows:
            print(f"Row {item['row']:4d}: {item['comment']}")
        
        print(f"\n{'='*80}\n")
        print(f"📋 SUMMARY:")
        print(f"   Total matching rows: {len(matching_rows)}")
        
        row_numbers = [item['row'] for item in matching_rows]
        print(f"   Row numbers: {row_numbers}\n")
        
        if len(row_numbers) > 0:
            min_row = min(row_numbers)
            max_row = max(row_numbers)
            print(f"📝 To retry these specific rows, you can:")
            print(f"   1. Set START_ROW={min_row} and END_ROW={max_row} in config.txt")
            print(f"   2. Or list them individually: {', '.join(map(str, row_numbers))}\n")
    else:
        print("❌ No rows found with those specific timestamps.\n")
        print("Searching for any 'Liberty ID not found' rows instead...\n")
        
        # Fallback search
        liberty_id_not_found_rows = []
        for row_num, cell_value in enumerate(col_a, start=1):
            if row_num == 1:
                continue
            if cell_value and "Liberty ID not found" in str(cell_value):
                liberty_id_not_found_rows.append({
                    'row': row_num,
                    'comment': cell_value
                })
        
        if liberty_id_not_found_rows:
            print(f"Found {len(liberty_id_not_found_rows)} rows with 'Liberty ID not found':\n")
            for item in liberty_id_not_found_rows[:20]:  # Show first 20
                print(f"Row {item['row']:4d}: {item['comment']}")
            if len(liberty_id_not_found_rows) > 20:
                print(f"... and {len(liberty_id_not_found_rows) - 20} more")
    
    print("\n" + "="*80 + "\n")

if __name__ == "__main__":
    main()
