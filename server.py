import asyncio
import serial
import serial.tools.list_ports
from aiohttp import web
import os

# --- CONFIG ---
BAUD_RATE = 115200
HTTP_PORT = 8080

# --- GLOBAL STATE ---
connected_ws = set()

# --- HARDWARE DISCOVERY ---
def find_arduino():
    """Automatically finds the port with an Arduino/ESP32"""
    ports = list(serial.tools.list_ports.comports())
    print(f"🔍 Scanning {len(ports)} ports...")
    for p in ports:
        if any(x in p.description for x in ["CP210", "USB", "Serial", "Arduino", "CH340"]):
            return p.device
    return None

# --- WEBSOCKET HANDLER ---
async def websocket_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    connected_ws.add(ws)
    try:
        async for msg in ws: pass 
    finally:
        connected_ws.remove(ws)
    return ws

# --- UNIVERSAL FILE HANDLER (THE FIX) ---
async def file_handler(request):
    # Get the file name from the URL (e.g., /physical_task.html)
    filename = request.match_info.get('name', 'index.html')
    
    # Security: prevent users from going up directories (e.g. ../../passwords)
    if '..' in filename or filename.startswith('/'):
        return web.Response(status=403, text="Forbidden")

    # If simple slash '/', serve index.html
    if not filename: 
        filename = 'index.html'

    # Check if file exists
    if os.path.exists(filename):
        return web.FileResponse(filename)
    else:
        return web.Response(status=404, text=f"File '{filename}' not found on server.")

# --- SERIAL BRIDGE TASK ---
async def serial_listener():
    port_name = find_arduino()
    if not port_name:
        print("❌ NO HARDWARE FOUND! (Web server still running)")
        return

    print(f"✅ Connected to Hardware on: {port_name}")
    try:
        reader = serial.Serial(port_name, BAUD_RATE, timeout=0.1)
        while True:
            if reader.in_waiting > 0:
                line = reader.readline().decode('utf-8', errors='ignore').strip()
                if line: 
                    # Broadcast to VR
                    if line == "EVENT_INSERTED":
                        for ws in list(connected_ws): await ws.send_str("DOCKED")
                    elif line == "EVENT_REMOVED":
                        for ws in list(connected_ws): await ws.send_str("REMOVED")
            await asyncio.sleep(0.01)
    except Exception as e:
        print(f"❌ Serial Connection Error: {e}")

# --- BACKGROUND TASKS ---
async def start_bg(app):
    app['serial_task'] = asyncio.create_task(serial_listener())

async def cleanup_bg(app):
    app['serial_task'].cancel()
    await app['serial_task']

# --- MAIN APP ---
app = web.Application()

# 1. WebSocket Route
app.router.add_get('/ws', websocket_handler)

# 2. Root Route (/) -> serves index.html
app.router.add_get('/', file_handler)

# 3. Universal Route (/{name}) -> serves physical_task.html, etc.
app.router.add_get('/{name}', file_handler)

app.on_startup.append(start_bg)
app.on_cleanup.append(cleanup_bg)

if __name__ == '__main__':
    print("--- 🚀 UNIVERSAL SERVER STARTED ---")
    print(f"Serving files from: {os.getcwd()}")
    web.run_app(app, port=HTTP_PORT)