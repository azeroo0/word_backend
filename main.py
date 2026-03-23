from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from db import engine, Base
from api import auth, meetings, summary
from ws.stt_relay import stt_websocket_endpoint

app = FastAPI(title="See The Word API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(meetings.router, prefix="/api")
app.include_router(summary.router, prefix="/api")


@app.websocket("/ws/stt")
async def stt_ws(websocket: WebSocket):
    await stt_websocket_endpoint(websocket)


@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.get("/health")
async def health():
    return {"status": "ok"}