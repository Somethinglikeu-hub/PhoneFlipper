#!/data/data/com.termux/files/usr/bin/bash
# Restart PhoneFlipper backend

PROJECT_DIR="/data/data/com.termux/files/home/PhoneFlipper"

"$PROJECT_DIR/stop.sh"
sleep 1
"$PROJECT_DIR/start.sh"
