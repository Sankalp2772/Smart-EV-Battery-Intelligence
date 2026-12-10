"""WebSocket route for real-time telemetry, predictions, and alerts (/ws/telemetry)."""

import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.app.mqtt.hivemq_manager import hivemq_manager, ws_hub

router = APIRouter()


@router.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket) -> None:
    """Push live MQTT updates, thermal forecasts, and alerts to connected dashboards."""
    ws_hub.set_loop(asyncio.get_running_loop())
    await ws_hub.connect(websocket)
    try:
        # Send immediate initial state snapshot
        await websocket.send_json(
            {
                "type": "initial_state",
                "mqtt_status": hivemq_manager.get_status(),
            }
        )
        while True:
            # Keep connection alive and handle client ping messages
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_hub.disconnect(websocket)
    except Exception:
        ws_hub.disconnect(websocket)
