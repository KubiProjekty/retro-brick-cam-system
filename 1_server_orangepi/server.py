import asyncio
import io
import os
import subprocess
from datetime import datetime
from aiohttp import web, WSMsgType
from PIL import Image

PORT = 8088
RECORDINGS_DIR = "/mnt/retro_cam_recordings"

viewers_hd = set()
viewers_tv = set()
viewers_vf = set()

recording_process = None
recording_file = None

def resize_jpeg(jpeg_bytes, size):
    try:
        img = Image.open(io.BytesIO(jpeg_bytes))
        img = img.resize(size, Image.Resampling.BILINEAR)
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=75)
        return out.getvalue()
    except Exception:
        return None

def start_recording(mode):
    global recording_process, recording_file
    if recording_process is not None:
        return os.path.basename(recording_file)

    os.makedirs(RECORDINGS_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    recording_file = os.path.join(RECORDINGS_DIR, f"REC_{mode.upper()}_{ts}.mp4")

    vf_filter = "null"
    if mode == "vhs":
        vf_filter = (
            "chromashift=cbh=-3:crh=3,"
            "noise=alls=14:allf=t+u,"
            "eq=contrast=1.1:saturation=1.25:brightness=0.02,"
            "drawtext=text='PLAY  %{localtime\\:%d.%m.%Y  %H\\:%M\\:%S}':"
            "x=30:y=h-55:fontsize=26:fontcolor=white:shadowcolor=black:shadowx=2:shadowy=2"
        )
    elif mode == "super8":
        vf_filter = (
            "vignette=PI/4,"
            "noise=alls=18:allf=t,"
            "colorbalance=rs=0.08:gs=0.03:bs=-0.10,"
            "eq=contrast=1.15:saturation=0.9"
        )

    cmd = [
        "ffmpeg", "-y",
        "-use_wallclock_as_timestamps", "1", "-f", "mjpeg", "-i", "pipe:0", "-r", "15",
        "-vf", vf_filter,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        recording_file
    ]
    recording_process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    print(f"[REC START] {recording_file}")
    return os.path.basename(recording_file)

def stop_recording():
    global recording_process, recording_file
    if recording_process is not None:
        try:
            recording_process.stdin.close()
            recording_process.wait(timeout=5)
        except Exception:
            recording_process.kill()
        saved = os.path.basename(recording_file)
        recording_process = None
        recording_file = None
        print(f"[REC STOP] Zapisano: {saved}")
        return saved
    return None

async def ws_camera_handler(request):
    ws = web.WebSocketResponse(max_msg_size=2*1024*1024)
    await ws.prepare(request)
    print("[KAMERA] Połączono z ESP32-S3-CAM!")

    try:
        async for msg in ws:
            if msg.type == WSMsgType.BINARY:
                data = msg.data
                if len(data) < 2:
                    continue
                pkt_type = data[0]  # 0x01 = JPEG Video, 0x02 = PCM Audio
                payload = data[1:]

                if pkt_type == 0x01:
                    for v in list(viewers_hd):
                        try:
                            if not v._req.transport.is_closing() and v._writer.transport.get_write_buffer_size() < 65536: await v.send_bytes(data)
                        except Exception:
                            viewers_hd.discard(v)

                    if recording_process and recording_process.stdin:
                        try:
                            recording_process.stdin.write(payload)
                            recording_process.stdin.flush()
                        except Exception:
                            pass

                    if viewers_tv:
                        tv_jpg = resize_jpeg(payload, (320, 240))
                        if tv_jpg:
                            for v in list(viewers_tv):
                                try:
                                    await v.send_bytes(b"\x01" + tv_jpg)
                                except Exception:
                                    viewers_tv.discard(v)

                    if viewers_vf:
                        vf_jpg = resize_jpeg(payload, (240, 240))
                        if vf_jpg:
                            for v in list(viewers_vf):
                                try:
                                    await v.send_bytes(b"\x01" + vf_jpg)
                                except Exception:
                                    viewers_vf.discard(v)

                elif pkt_type == 0x02:
                    for v in list(viewers_hd | viewers_tv):
                        try:
                            if not v._req.transport.is_closing() and v._writer.transport.get_write_buffer_size() < 65536: await v.send_bytes(data)
                        except Exception:
                            viewers_hd.discard(v)
                            viewers_tv.discard(v)
    finally:
        print("[KAMERA] Rozłączono ESP32-S3-CAM.")
    return ws

async def ws_viewer_handler(request):
    role = request.match_info.get("role", "hd")
    ws = web.WebSocketResponse()
    await ws.prepare(request)

    target_set = viewers_hd if role == "hd" else (viewers_tv if role == "tv" else viewers_vf)
    target_set.add(ws)
    print(f"[WIDZ:{role.upper()}] Dołączył. Aktywnych: {len(target_set)}")

    try:
        async for msg in ws:
            pass
    finally:
        target_set.discard(ws)
    return ws

async def api_rec_handler(request):
    data = await request.json()
    action = data.get("action")
    mode = data.get("mode", "clean")
    if action == "start":
        fname = start_recording(mode)
        return web.json_response({"status": "recording", "file": fname})
    else:
        fname = stop_recording()
        return web.json_response({"status": "stopped", "file": fname})

async def index_handler(request):
    return web.FileResponse("1_server_orangepi/static/index.html")

app = web.Application()
app.router.add_get("/", index_handler)
app.router.add_get("/ws/camera", ws_camera_handler)
app.router.add_get("/ws/viewer/{role}", ws_viewer_handler)
app.router.add_post("/api/rec", api_rec_handler)

if __name__ == "__main__":
    print(f"=== Retro Brick Cam Server działa na porcie {PORT} ===")
    web.run_app(app, host="0.0.0.0", port=PORT)
