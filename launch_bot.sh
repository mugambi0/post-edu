#!/bin/bash

# Liberty Bot Web Launcher for Linux/Mac
# This script sets up and launches the Liberty Bot web interface

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print header
echo -e "\n${BLUE}"
cat << "EOF"
╔══════════════════════════════════════════════════════════════════════════╗
║                                                                          ║
║                    🚀 LIBERTY BOT WEB LAUNCHER 🚀                       ║
║                                                                          ║
║                   Modern Browser Interface for Bot Control              ║
║                                                                          ║
╚══════════════════════════════════════════════════════════════════════════╝
EOF
echo -e "${NC}\n"

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check Python version
echo -e "${BLUE}▶ Checking Python Version${NC}"
PYTHON_CMD=$(which python3 || which python)

if [ -z "$PYTHON_CMD" ]; then
    echo -e "${RED}❌ Python not found. Please install Python 3.8+${NC}"
    exit 1
fi

PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
echo -e "${GREEN}✅ Python ${PYTHON_VERSION}${NC}"
echo -e "   Executable: ${PYTHON_CMD}\n"

# Check if Flask is installed
echo -e "${BLUE}▶ Checking Dependencies${NC}"
if ! $PYTHON_CMD -c "import flask" 2>/dev/null; then
    echo -e "${YELLOW}⚠️  Flask not found, installing dependencies...${NC}"
    
    if [ -f "requirements.txt" ]; then
        echo -e "   Installing from requirements.txt..."
        $PYTHON_CMD -m pip install --upgrade pip > /dev/null 2>&1
        $PYTHON_CMD -m pip install -r requirements.txt > /dev/null 2>&1
        echo -e "${GREEN}✅ Dependencies installed${NC}\n"
    else
        echo -e "${RED}❌ requirements.txt not found${NC}"
        exit 1
    fi
else
    echo -e "${GREEN}✅ All dependencies present${NC}\n"
fi

# Check config.txt
echo -e "${BLUE}▶ Checking Configuration${NC}"
if [ ! -f "config.txt" ]; then
    echo -e "${RED}❌ config.txt not found${NC}"
    exit 1
fi
echo -e "${GREEN}✅ config.txt found${NC}\n"

# Check templates
echo -e "${BLUE}▶ Checking Templates${NC}"
if [ ! -f "templates/index.html" ]; then
    echo -e "${RED}❌ templates/index.html not found${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Templates present${NC}\n"

# Launch the bot
echo -e "${BLUE}▶ Starting Liberty Bot Web Launcher${NC}"
echo -e "${YELLOW}⏳ Starting server...${NC}\n"

# Use Python to launch
$PYTHON_CMD launch_web.py

