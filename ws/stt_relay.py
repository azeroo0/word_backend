import json
import asyncio
import websockets
from fastapi import WebSocket, WebSocketDisconnect
from jose import JWTError, jwt

from core.config import settings


async def stt_websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    try:
        auth_msg = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
        data = json.loads(auth_msg)
        token = data.get("token", "")
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        _ = payload.get("sub")
    except (JWTError, asyncio.TimeoutError, Exception):
        await websocket.close(code=4001, reason="인증 실패")
        return

    if not settings.DEEPGRAM_API_KEY:
        await websocket.send_text(json.dumps({"error": "Deepgram API 키가 설정되지 않았습니다."}))
        await websocket.close()
        return

    deepgram_url = (
        "wss://api.deepgram.com/v1/listen"
        "?language=ko&model=nova-2&punctuate=true&diarize=true&interim_results=true"
    )

    try:
        async with websockets.connect(
            deepgram_url,
            extra_headers={"Authorization": f"Token {settings.DEEPGRAM_API_KEY}"},
        ) as dg_ws:

            async def client_to_deepgram():
                try:
                    while True:
                        data = await websocket.receive_bytes()
                        await dg_ws.send(data)
                except WebSocketDisconnect:
                    await dg_ws.close()

            async def deepgram_to_client():
                try:
                    async for message in dg_ws:
                        result = json.loads(message)
                        channel = result.get("channel", {})
                        alternatives = channel.get("alternatives", [])
                        if alternatives:
                            transcript = alternatives[0].get("transcript", "")
                            is_final = result.get("is_final", False)
                            words = alternatives[0].get("words", [])
                            speaker = words[0].get("speaker", 0) if words else 0
                            await websocket.send_text(json.dumps({
                                "transcript": transcript,
                                "is_final": is_final,
                                "speaker": speaker,
                            }))
                except Exception:
                    pass

            await asyncio.gather(client_to_deepgram(), deepgram_to_client())

    except Exception as e:
        await websocket.send_text(json.dumps({"error": str(e)}))
        await websocket.close()