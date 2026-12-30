import asyncio
import io
import os
import struct
import subprocess
from datetime import datetime
from aiohttp import web, WSMsgType
from PIL import Image

PORT = 8088
TCP_CAM_PORT = 8089
RECORDINGS_DIR = "/mnt/retro_cam_recordings"

viewers_hd = set()
viewers_mobile = set()
viewers_eco = set()
viewers_tv = set()
viewers_vf = set()

recording_process = None
recording_file = None
audio_process = None
audio_temp_file = None

def resize_jpeg(jpeg_bytes, size, quality=65):
    try:
        img = Image.open(io.BytesIO(jpeg_bytes))
        img = img.resize(size, Image.Resampling.NEAREST)
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=quality)
        return out.getvalue()
    except Exception:
        return None

def start_recording(mode):
    global recording_process, recording_file, audio_process, audio_temp_file
    if recording_process is not None:
        return os.path.basename(recording_file)

    os.makedirs(RECORDINGS_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    recording_file = os.path.join(RECORDINGS_DIR, f"REC_{mode.upper()}_{ts}.mp4")

    vf_filter = "transpose=2,hflip"
    if mode == "vhs":
        vf_filter = (
            "transpose=2,hflip,chromashift=cbh=-3:crh=3,"
            "noise=alls=14:allf=t+u,"
            "eq=contrast=1.1:saturation=1.25:brightness=0.02,"
            "drawtext=text='PLAY  %{localtime\\:%d.%m.%Y  %H\\:%M\\:%S}':"
            "x=30:y=h-55:fontsize=26:fontcolor=white:shadowcolor=black:shadowx=2:shadowy=2"
        )
    elif mode == "super8":
        vf_filter = (
            "transpose=2,hflip,vignette=PI/4,"
            "noise=alls=18:allf=t,"
            "colorbalance=rs=0.08:gs=0.03:bs=-0.10,"
            "eq=contrast=1.15:saturation=0.9"
        )

    cmd = [
        "ffmpeg", "-y",
        "-use_wallclock_as_timestamps", "1", "-f", "mjpeg", "-i", "pipe:0", "-r", "25",
        "-vf", vf_filter,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        recording_file
    ]
    audio_temp_file = os.path.join(RECORDINGS_DIR, f".tmp_audio_{ts}.wav")
    audio_process = subprocess.Popen(["arecord", "-D", "plughw:0,0", "-f", "S16_LE", "-r", "16000", "-c", "1", audio_temp_file], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    recording_process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    print(f"[REC START] {recording_file}")
    return os.path.basename(recording_file)

def stop_recording():
    global recording_process, recording_file, audio_process, audio_temp_file
    if recording_process is not None:
        try:
            recording_process.stdin.close()
            recording_process.wait(timeout=60)
        except Exception:
            recording_process.kill()
        if audio_process is not None:
            audio_process.terminate()
            try: audio_process.wait(timeout=3)
            except Exception: audio_process.kill()
            audio_process = None
        if audio_temp_file and os.path.exists(audio_temp_file) and os.path.getsize(audio_temp_file) > 1000:
            merged_file = recording_file.replace(".mp4", "_AV.mp4")
            subprocess.run(["ffmpeg", "-y", "-i", recording_file, "-i", audio_temp_file, "-c:v", "copy", "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart", merged_file], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(merged_file) and os.path.getsize(merged_file) > 1000:
                os.replace(merged_file, recording_file)
        if audio_temp_file and os.path.exists(audio_temp_file):
            os.remove(audio_temp_file)
        audio_temp_file = None
        os.sync()
        saved = os.path.basename(recording_file)
        recording_process = None
        recording_file = None
        print(f"[REC STOP] Zapisano: {saved}")
        return saved
    return None

async def safe_send(ws_set, payload_bytes):
    for v in list(ws_set):
        try:
            if not v._req.transport.is_closing() and v._writer.transport.get_write_buffer_size() < 49152:
                await v.send_bytes(payload_bytes)
        except Exception:
            ws_set.discard(v)

async def process_camera_packet(pkt_type, payload):
    if pkt_type == 0x01:
        if viewers_hd:
            await safe_send(viewers_hd, b"\x01" + payload)

        if viewers_mobile:
            mob_jpg = resize_jpeg(payload, (480, 360), quality=65)
            if mob_jpg:
                await safe_send(viewers_mobile, b"\x01" + mob_jpg)

        if viewers_eco:
            eco_jpg = resize_jpeg(payload, (320, 240), quality=58)
            if eco_jpg:
                await safe_send(viewers_eco, b"\x01" + eco_jpg)

        if recording_process and recording_process.stdin:
            try:
                recording_process.stdin.write(payload)
                recording_process.stdin.flush()
            except Exception:
                pass

        if viewers_tv:
            tv_jpg = resize_jpeg(payload, (320, 240), quality=65)
            if tv_jpg:
                await safe_send(viewers_tv, b"\x01" + tv_jpg)

        if viewers_vf:
            vf_jpg = resize_jpeg(payload, (240, 240), quality=65)
            if vf_jpg:
                await safe_send(viewers_vf, b"\x01" + vf_jpg)

    elif pkt_type == 0x02:
        await safe_send(viewers_hd | viewers_mobile | viewers_eco | viewers_tv, b"\x02" + payload)

async def tcp_camera_client(reader, writer):
    print("[KAMERA TCP] Połączono z ESP32-S3-CAM (Tryb Turbo 30 FPS)!")
    try:
        while True:
            header = await asyncio.wait_for(reader.readexactly(5), timeout=3.0)
            pkt_type = header[0]
            pkt_len = struct.unpack("<I", header[1:5])[0]
            if pkt_len > 200000:
                break
            payload = await asyncio.wait_for(reader.readexactly(pkt_len), timeout=3.0)
            await process_camera_packet(pkt_type, payload)
    except Exception:
        pass
    finally:
        print("[KAMERA TCP] Rozłączono ESP32-S3-CAM.")
        writer.close()

async def ws_camera_handler(request):
    ws = web.WebSocketResponse(max_msg_size=2*1024*1024)
    await ws.prepare(request)
    print("[KAMERA WS] Połączono z ESP32-S3-CAM!")
    try:
        async for msg in ws:
            if msg.type == WSMsgType.BINARY and len(msg.data) >= 2:
                await process_camera_packet(msg.data[0], msg.data[1:])
    finally:
        print("[KAMERA WS] Rozłączono.")
    return ws

async def ws_viewer_handler(request):
    role = request.match_info.get("role", "hd")
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    roles = {"hd": viewers_hd, "mobile": viewers_mobile, "eco": viewers_eco, "tv": viewers_tv, "vf": viewers_vf}
    target_set = roles.get(role, viewers_hd)
    target_set.add(ws)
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

async def main():
    tcp_server = await asyncio.start_server(tcp_camera_client, "0.0.0.0", TCP_CAM_PORT)
    app = web.Application()
    app.router.add_get("/", index_handler)
    app.router.add_get("/ws/camera", ws_camera_handler)
    app.router.add_get("/ws/viewer/{role}", ws_viewer_handler)
    app.router.add_post("/api/rec", api_rec_handler)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print(f"=== Retro Brick Cam Server działa (HTTP:{PORT}, TCP_CAM:{TCP_CAM_PORT}) ===")
    async with tcp_server:
        await tcp_server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
