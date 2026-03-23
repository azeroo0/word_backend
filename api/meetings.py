from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from datetime import datetime

from db import get_db
from models.user import User
from models.meeting import Meeting, Speaker, Transcript, Memo
from schemas.meeting import (
    MeetingCreate, MeetingResponse, MeetingEnd,
    SpeakerCreate, SpeakerResponse,
    TranscriptCreate, TranscriptResponse,
    MemoCreate, MemoResponse,
)
from core.security import get_current_user

router = APIRouter(prefix="/meetings", tags=["meetings"])

MEETING_OPTIONS = [
    selectinload(Meeting.speakers),
    selectinload(Meeting.transcripts),
    selectinload(Meeting.memos),
    selectinload(Meeting.summary),
]


async def get_meeting_or_404(meeting_id: int, user: User, db: AsyncSession) -> Meeting:
    result = await db.execute(
        select(Meeting)
        .where(Meeting.id == meeting_id, Meeting.user_id == user.id)
        .options(*MEETING_OPTIONS)
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="회의를 찾을 수 없습니다.")
    return meeting


def meeting_to_response(meeting: Meeting) -> MeetingResponse:
    return MeetingResponse(
        id=meeting.id,
        title=meeting.title,
        started_at=meeting.started_at,
        ended_at=meeting.ended_at,
        speakers=[SpeakerResponse.model_validate(s) for s in meeting.speakers],
        transcripts=[TranscriptResponse.model_validate(t) for t in meeting.transcripts],
        memos=[MemoResponse.model_validate(m) for m in meeting.memos],
        summary=meeting.summary.content if meeting.summary else None,
    )


@router.post("", response_model=MeetingResponse, status_code=201)
async def create_meeting(
    body: MeetingCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    meeting = Meeting(user_id=user.id, title=body.title)
    db.add(meeting)
    await db.commit()
    await db.refresh(meeting)
    meeting.speakers = []
    meeting.transcripts = []
    meeting.memos = []
    meeting.summary = None
    return meeting_to_response(meeting)


@router.get("", response_model=list[MeetingResponse])
async def list_meetings(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Meeting)
        .where(Meeting.user_id == user.id)
        .options(*MEETING_OPTIONS)
        .order_by(Meeting.started_at.desc())
    )
    return [meeting_to_response(m) for m in result.scalars()]


@router.get("/{meeting_id}", response_model=MeetingResponse)
async def get_meeting(
    meeting_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    meeting = await get_meeting_or_404(meeting_id, user, db)
    return meeting_to_response(meeting)


@router.patch("/{meeting_id}/end", response_model=MeetingResponse)
async def end_meeting(
    meeting_id: int,
    body: MeetingEnd,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    meeting = await get_meeting_or_404(meeting_id, user, db)
    meeting.ended_at = datetime.utcnow()
    if body.title:
        meeting.title = body.title
    await db.commit()
    return meeting_to_response(await get_meeting_or_404(meeting_id, user, db))


@router.delete("/{meeting_id}", status_code=204)
async def delete_meeting(
    meeting_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    meeting = await get_meeting_or_404(meeting_id, user, db)
    await db.delete(meeting)
    await db.commit()


@router.post("/{meeting_id}/speakers", response_model=SpeakerResponse, status_code=201)
async def add_speaker(
    meeting_id: int,
    body: SpeakerCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_meeting_or_404(meeting_id, user, db)
    speaker = Speaker(meeting_id=meeting_id, name=body.name, color=body.color)
    db.add(speaker)
    await db.commit()
    await db.refresh(speaker)
    return speaker


@router.post("/{meeting_id}/transcripts", response_model=TranscriptResponse, status_code=201)
async def add_transcript(
    meeting_id: int,
    body: TranscriptCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_meeting_or_404(meeting_id, user, db)
    transcript = Transcript(meeting_id=meeting_id, speaker_id=body.speaker_id, text=body.text)
    db.add(transcript)
    await db.commit()
    await db.refresh(transcript)
    return transcript


@router.post("/{meeting_id}/memos", response_model=MemoResponse, status_code=201)
async def add_memo(
    meeting_id: int,
    body: MemoCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_meeting_or_404(meeting_id, user, db)
    memo = Memo(meeting_id=meeting_id, content=body.content)
    db.add(memo)
    await db.commit()
    await db.refresh(memo)
    return memo