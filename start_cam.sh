#!/bin/bash
pkill -f "1_server_orangepi/server.py" 2>/dev/null
pkill -f "cloudflared tunnel" 2>/dev/null
sleep 1

cd /home/kubi/retro-brick-cam-system
setsid python3 1_server_orangepi/server.py > /tmp/retro_server.log 2>&1 < /dev/null &
sleep 2

setsid cloudflared tunnel --protocol http2 --url http://localhost:8088 > /tmp/retro_tunnel.log 2>&1 < /dev/null &
echo "Uruchamianie serwera i tunelu Cloudflare (czekaj 12 sekund)..."
sleep 12

LINK=$(grep -o 'https://[a-zA-Z0-9.-]*\.trycloudflare\.com' /tmp/retro_tunnel.log | head -n 1)
echo "$LINK" > /mnt/retro_cam_recordings/AKTUALNY_LINK.txt

echo "=========================================================="
echo " LOKALNIE (Wi-Fi):  http://$(hostname -I | awk '{print $1}'):8088"
echo " ZDALNIE (Internet): $LINK"
echo " (Link zapisano też na pendrive w AKTUALNY_LINK.txt)"
echo "=========================================================="
