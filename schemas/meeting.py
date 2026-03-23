from pydantic import BaseModel
from datetime import datetime


class SpeakerCreate(BaseModel):
    name: str
    color: str = "#6366f1"


class SpeakerResponse(BaseModel):
    id: int
    name: str
    color: str

    class Config:
        from_attributes = True


class TranscriptCreate(BaseModel):
    speaker_id: int | None = None
    text: str


class TranscriptResponse(BaseModel):
    id: int
    speaker_id: int | None
    text: str
    timestamp: datetime

    class Config:
        from_attributes = True


class MemoCreate(BaseModel):
    content: str


class MemoResponse(BaseModel):
    id: int
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class MeetingCreate(BaseModel):
    title: str = "새 회의"


class MeetingResponse(BaseModel):
    id: int
    title: str
    started_at: datetime
    ended_at: datetime | None
    speakers: list[SpeakerResponse] = []
    transcripts: list[TranscriptResponse] = []
    memos: list[MemoResponse] = []
    summary: str | None = None

    class Config:
        from_attributes = True


class MeetingEnd(BaseModel):
    title: str | None = None