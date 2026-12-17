import asyncio, io, os, struct, subprocess
from datetime import datetime
from aiohttp import web, WSMsgType
from PIL import Image

PORT = 8088
TCP_CAM_PORT = 8089
RECORDINGS_DIR = "/mnt/retro_cam_recordings"

viewers_hd, viewers_mobile, viewers_eco, viewers_tv, viewers_vf = set(), set(), set(), set(), set()
rec_active = False
rec_mode = "clean"
rec_ts = ""
vid_file = None
aud_file = None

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
    global rec_active, rec_mode, rec_ts, vid_file, aud_file
    if rec_active:
        return f"REC_{rec_mode.upper()}_{rec_ts}.mp4"
    os.makedirs(RECORDINGS_DIR, exist_ok=True)
    rec_mode = mode
    rec_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    vid_file = open(os.path.join(RECORDINGS_DIR, f".tmp_{rec_ts}.mjpeg"), "wb")
    aud_file = open(os.path.join(RECORDINGS_DIR, f".tmp_{rec_ts}.pcm"), "wb")
    rec_active = True
    return f"REC_{rec_mode.upper()}_{rec_ts}.mp4"

def stop_recording():
    global rec_active, vid_file, aud_file
    if not rec_active:
        return None
    rec_active = False
    v_path = vid_file.name
    a_path = aud_file.name
    vid_file.close()
    aud_file.close()
    out_name = f"REC_{rec_mode.upper()}_{rec_ts}.mp4"
    out_path = os.path.join(RECORDINGS_DIR, out_name)

    vf_filter = "null"
    if rec_mode == "vhs":
        vf_filter = "chromashift=cbh=-3:crh=3,noise=alls=14:allf=t+u,eq=contrast=1.1:saturation=1.25:brightness=0.02"
    elif rec_mode == "super8":
        vf_filter = "vignette=PI/4,noise=alls=18:allf=t,colorbalance=rs=0.08:gs=0.03:bs=-0.10,eq=contrast=1.15:saturation=0.9"

    has_audio = os.path.exists(a_path) and os.path.getsize(a_path) > 1000
    cmd = ["ffmpeg", "-y", "-r", "22", "-f", "mjpeg", "-i", v_path]
    if has_audio:
        cmd += ["-f", "s16le", "-ar", "16000", "-ac", "1", "-i", a_path]
    cmd += ["-vf", vf_filter, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22", "-pix_fmt", "yuv420p"]
    if has_audio:
        cmd += ["-c:a", "aac", "-b:a", "64k", "-shortest"]
    cmd += ["-movflags", "+faststart", out_path]

    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for p in (v_path, a_path):
        if os.path.exists(p): os.remove(p)
    return out_name

async def safe_send(ws_set, payload_bytes):
    for v in list(ws_set):
        try:
            if not v._req.transport.is_closing() and v._writer.transport.get_write_buffer_size() < 49152:
                await v.send_bytes(payload_bytes)
        except Exception:
            ws_set.discard(v)

async def process_camera_packet(pkt_type, payload):
    if pkt_type == 0x01:
        if rec_active and vid_file:
            vid_file.write(payload)
        if viewers_hd: await safe_send(viewers_hd, b"\x01" + payload)
        if viewers_mobile:
            m = resize_jpeg(payload, (480, 360), 65)
            if m: await safe_send(viewers_mobile, b"\x01" + m)
        if viewers_eco:
            e = resize_jpeg(payload, (320, 240), 58)
            if e: await safe_send(viewers_eco, b"\x01" + e)
        if viewers_tv:
            t = resize_jpeg(payload, (320, 240), 65)
            if t: await safe_send(viewers_tv, b"\x01" + t)
        if viewers_vf:
            vf = resize_jpeg(payload, (240, 240), 65)
            if vf: await safe_send(viewers_vf, b"\x01" + vf)
    elif pkt_type == 0x02:
        if rec_active and aud_file:
            aud_file.write(payload)
        await safe_send(viewers_hd | viewers_mobile | viewers_eco | viewers_tv, b"\x02" + payload)

async def tcp_camera_client(reader, writer):
    print("[KAMERA �CPM Połączono!")
    try:
        while True:
            header = await asyncio.wait_for(reader.readexactly(5), timeout=3.0)
            pkt_type = header[0]
            pkt_len = struct.unpack("<I", header[1:5])[0]
            if pkt_len > 200000: break
            payload = await asyncio.wait_for(reader.readexactly(pkt_len), timeout=3.0)
            await process_camera_packet(pkt_type, payload)
    except Exception:
        pass
    finally:
        writer.close()

async def ws_camera_handler(request):
    ws = web.WebSocketResponse(max_msg_size=2*1024*1024)
    await ws.prepare(request)
    try:
        async for msg in ws:
            if msg.type == WSMsgType.BINARY and len(msg.data) >= 2:
                await process_camera_packet(msg.data[0], msg.data[1:])
    finally:
        pass
    return ws

async def ws_viewer_handler(request):
    role = request.match_info.get("role", "hd")
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    roles = {"hd": viewers_hd, "mobile": viewers_mobile, "eco": viewers_eco, "tv": viewers_tv, "vf": viewers_vf}
    target = roles.get(role, viewers_hd)
    target.add(ws)
    try:
        async for msg in ws: pass
    finally:
        target.discard(ws)
    return ws

async def api_rec_handler(request):
    data = await request.json()
    if data.get("action") == "start":
        return web.json_response({"status": "recording", "file": start_recording(data.get("mode", "clean"))})
    else:
        fname = await asyncio.to_thread(stop_recording)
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
    await web.TCPSite(runner, "0.0.0.0", PORT)).start()
    print(f"=== Serwer działa (HTTP:{PORT}, TCP:{TCP_CAM_PORT}) ===")
    async with tcp_server:
        await tcp_server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
