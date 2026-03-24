#!/usr/bin/env python3
"""
Check which rows are missing Liberty IDs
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
    
    missing_ids = []
    found_ids = []
    
    print("\n" + "="*80)
    print("SCANNING FOR MISSING LIBERTY IDs")
    print("="*80 + "\n")
    
    for row_num, cell_value in enumerate(col_a, start=1):
        if row_num == 1:  # Skip header
            continue
        
        # Check if this row has a proper Liberty ID
        if cell_value and "Your Liberty University ID is:" in cell_value:
            found_ids.append(row_num)
        elif cell_value and ("Liberty ID not found" in cell_value or "⚠️" in cell_value or "❌" in cell_value):
            missing_ids.append(row_num)
    
    print(f"✅ ROWS WITH LIBERTY IDs ({len(found_ids)} rows):")
    print(f"   {found_ids}\n")
    
    print(f"❌ ROWS MISSING LIBERTY IDs ({len(missing_ids)} rows):")
    if missing_ids:
        print(f"   {missing_ids}\n")
        
        # Show range for config
        if missing_ids:
            min_row = min(missing_ids)
            max_row = max(missing_ids)
            print(f"📝 To retry these rows, set in config.txt:")
            print(f"   START_ROW={min_row}")
            print(f"   END_ROW={max_row}\n")
    else:
        print("   None - all rows have Liberty IDs! ✅\n")
    
    print("="*80 + "\n")

if __name__ == "__main__":
    main()
