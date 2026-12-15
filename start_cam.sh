#!/bin/bash
sudo systemctl restart retro-cam-server retro-cam-tunnel
echo "Restartowanie usług systemowych (czekaj 10 sekund)..."
sleep 10
echo "=========================================================="
echo " LOKALNIE (Wi-Fi):  http://$(hostname -I | awk '{print $1}'):8088"
echo " ZDALNIE (Internet): $(cat /mnt/retro_cam_recordings/AKTUALNY_LINK.txt)"
echo "=========================================================="
