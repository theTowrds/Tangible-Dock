
# SERIAL_PORT = '/dev/cu.usbserial-A5069RR4' # <--- CHECK THIS
import asyncio
import websockets
import serial
import serial.tools.list_ports

# --- CONFIGURATION ---
# --- CONFIGURATION ---
# PASTE THE PATH THAT WORKED IN THE PREVIOUS STEP HERE:
SERIAL_PORT = '/dev/cu.usbserial-A5069RR4' 

BAUD_RATE = 115200

# Global set to track connected browsers (Headsets)
connected_clients = set()

async def serial_reader():
    """Listens to ESP32 and broadcasts to VR"""
    if not SERIAL_PORT:
        print("❌ ESP32 not found. Check cable.")
        return

    try:
        print(f"🔌 Connecting to Dock on {SERIAL_PORT}...")
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
        
        while True:
            if ser.in_waiting > 0:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                
                if line == "EVENT_INSERTED":
                    print(">>> 🟢 Sending DOCKED signal to VR")
                    # Broadcast to all connected headsets
                    if connected_clients:
                        await asyncio.gather(*[client.send("DOCKED") for client in connected_clients])
                
                elif line == "EVENT_REMOVED":
                    print(">>> 🔴 Sending REMOVED signal to VR")
                    if connected_clients:
                        await asyncio.gather(*[client.send("REMOVED") for client in connected_clients])
            
            await asyncio.sleep(0.01) # Yield to let the server run
            
    except Exception as e:
        print(f"Serial Error: {e}")

async def handler(websocket):
    """Handles new VR headset connections"""
    connected_clients.add(websocket)
    print("🥽 New VR Client Connected!")
    try:
        await websocket.wait_closed()
    finally:
        connected_clients.remove(websocket)
        print("🥽 VR Client Disconnected")

async def main():
    print("--- 🌉 TANGIBLE BRIDGE SERVER ---")
    print("1. Waiting for VR Headset on ws://localhost:8765")
    print("2. Listening to Physical Dock...")
    
    # Run both the Server and the Serial Listener at the same time
    await asyncio.gather(
        websockets.serve(handler, "0.0.0.0", 8765),
        serial_reader()
    )

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopping Bridge.")