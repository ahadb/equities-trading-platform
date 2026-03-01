#!/usr/bin/env python3
"""Simple WebSocket client to test blotter stream"""

import asyncio
import json
import sys

try:
    import websockets
except ImportError:
    print("Installing websockets...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "websockets"])
    import websockets


async def test_blotter_stream():
    """Connect to blotter WebSocket and print messages"""
    uri = "ws://localhost:8000/blotter/stream"
    
    print(f"Connecting to {uri}...")
    print("Press Ctrl+C to stop\n")
    
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected! Waiting for messages...\n")
            
            message_count = 0
            while True:
                data = await websocket.recv()
                message_count += 1
                
                # Parse JSON
                blotter_data = json.loads(data)
                
                # Print formatted
                print(f"--- Message #{message_count} ---")
                print(json.dumps(blotter_data, indent=2))
                print()
                
    except websockets.exceptions.ConnectionClosed:
        print("\nConnection closed by server")
    except KeyboardInterrupt:
        print("\n\nStopped by user")
    except Exception as e:
        print(f"\nError: {e}")


if __name__ == "__main__":
    asyncio.run(test_blotter_stream())

