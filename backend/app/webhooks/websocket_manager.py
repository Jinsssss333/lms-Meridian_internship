import json
from typing import Dict
from fastapi import WebSocket
from loguru import logger

class ConnectionManager:
    def __init__(self):
        # agent_id -> WebSocket
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, agent_id: str):
        await websocket.accept()
        self.active_connections[agent_id] = websocket
        logger.info(f"Agent {agent_id} connected via WebSocket.")

    def disconnect(self, agent_id: str):
        if agent_id in self.active_connections:
            del self.active_connections[agent_id]
            logger.info(f"Agent {agent_id} disconnected.")

    async def send_personal_message(self, message: dict, agent_id: str):
        websocket = self.active_connections.get(agent_id)
        if websocket:
            await websocket.send_json(message)

    async def broadcast(self, message: dict):
        for connection in self.active_connections.values():
            await connection.send_json(message)

    async def push_event(self, event_type: str, agent_id: str, payload: dict):
        """
        Push specific domain events like lead.assigned, lead.lock.conflict, lead.sla.breach
        """
        message = {
            "type": "event",
            "event": event_type,
            "payload": payload
        }
        await self.send_personal_message(message, agent_id)

manager = ConnectionManager()
