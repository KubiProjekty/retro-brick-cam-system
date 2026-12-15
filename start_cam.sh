#!/bin/bash
sudo rm -f /tmp/retro_tunnel.log
sudo systemctl restart retro-cam-server retro-cam-tunnel
echo "Uruchamianie serwera i tunelu (czekaj 10 sekund)..."
sleep 10
LINK=$(grep -o 'https://[a-zA-Z0-9.-]*\.trycloudflare\.com' /tmp/retro_tunnel.log | head -n 1)
echo "$LINK" > /mnt/retro_cam_recordings/AKTUALNY_LINK.txt
echo "=========================================================="
echo " LOKALNIE (Wi-Fi):  http://$(hostname -I | awk '{print $1}'):8088"
echo " ZDALNIE (Internet): $LINK"
echo "=========================================================="
