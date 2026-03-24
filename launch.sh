#!/bin/bash
# Liberty Bot Easy Launcher
# This script reads configuration from config.txt and runs the bot

set -e

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

clear
echo -e "${BLUE}╔════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║        Liberty University Application Bot            ║${NC}"
echo -e "${BLUE}║              Easy Launcher v1.0                       ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check if config.txt exists
if [ ! -f "config.txt" ]; then
    echo -e "${RED}❌ Error: config.txt not found!${NC}"
    echo "Please create config.txt with your settings."
    exit 1
fi

# Read configuration from config.txt
echo -e "${YELLOW}📄 Reading configuration from config.txt...${NC}"
echo ""

# Parse config.txt (ignore comments and empty lines)
while IFS='=' read -r key value; do
    # Skip comments and empty lines
    [[ "$key" =~ ^#.*$ ]] && continue
    [[ -z "$key" ]] && continue
    
    # Remove leading/trailing whitespace
    key=$(echo "$key" | xargs)
    value=$(echo "$value" | xargs)
    
    # Export as environment variable
    export "$key=$value"
done < config.txt

# Display current configuration
echo -e "${GREEN}✓ Configuration loaded:${NC}"
echo -e "  Sheet Name:    ${BLUE}${SHEET_NAME:-apply_liberty}${NC}"
echo -e "  Start Row:     ${BLUE}${START_ROW:-2}${NC}"
echo -e "  End Row:       ${BLUE}${END_ROW:-100}${NC}"
echo -e "  Stealth:       ${BLUE}${STEALTH_ENABLED:-true}${NC}"
echo -e "  Humanization:  ${BLUE}${HUMANIZATION_ENABLED:-true}${NC}"
echo -e "  Fast Mode:     ${BLUE}${HUMANIZATION_FAST:-false}${NC}"
echo -e "  Typing Speed:  ${BLUE}${TYPING_CPM:-400}${NC} CPM"
echo -e "  Auto Retry:    ${BLUE}${AUTO_RETRY_MISSING_IDS:-true}${NC}"
echo ""

# Check if Python script exists
if [ ! -f "apply_liberty_playwright_v2.py" ]; then
    echo -e "${RED}❌ Error: apply_liberty_playwright_v2.py not found!${NC}"
    exit 1
fi

# Check if credentials file exists
if [ ! -f "sele2025-94518f19ee42.json" ]; then
    echo -e "${YELLOW}⚠️  Warning: sele2025-94518f19ee42.json not found!${NC}"
    echo "Make sure you have the Google Sheets credentials file."
fi

# Check for retry mode argument
MODE="${1:-normal}"

if [ "$MODE" = "retry-all" ]; then
    echo -e "${YELLOW}🔄 RETRY MODE: Retrying ALL rows with missing Liberty IDs${NC}"
    read -p "Press Enter to continue or Ctrl+C to cancel..."
    echo ""
    echo -e "${GREEN}🚀 Starting Liberty Bot in retry-all mode...${NC}"
    python3 apply_liberty_playwright_v2.py retry-all
elif [ "$MODE" = "retry-range" ]; then
    echo -e "${YELLOW}🔄 RETRY MODE: Retrying missing IDs in range ${START_ROW} to ${END_ROW}${NC}"
    read -p "Press Enter to continue or Ctrl+C to cancel..."
    echo ""
    echo -e "${GREEN}🚀 Starting Liberty Bot in retry-range mode...${NC}"
    python3 apply_liberty_playwright_v2.py retry-range
else
    echo -e "${YELLOW}Ready to start processing rows ${START_ROW} to ${END_ROW}${NC}"
    read -p "Press Enter to continue or Ctrl+C to cancel..."
    echo ""
    echo -e "${GREEN}🚀 Starting Liberty Bot...${NC}"
    echo ""
    python3 apply_liberty_playwright_v2.py
fi

# Check exit status
if [ $? -eq 0 ]; then
    echo ""
    echo -e "${GREEN}✓ Bot completed successfully!${NC}"
else
    echo ""
    echo -e "${RED}❌ Bot encountered an error. Check the logs above.${NC}"
    exit 1
fi
