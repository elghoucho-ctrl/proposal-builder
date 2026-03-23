#!/bin/bash
# ============================================
# Proposal Builder — Double-click to launch
# ============================================

cd "$(dirname "$0")"

echo ""
echo "  Starting Proposal Builder..."
echo "  ----------------------------"
echo ""

# Activate the virtual environment
source venv/bin/activate

# Start the server
echo "  Opening in your browser now..."
echo ""
echo "  When you're done, just close this window to stop the server."
echo ""

# Open browser after a short delay (runs in background)
(sleep 2 && open "http://localhost:8001") &

# Run the app
python app.py
