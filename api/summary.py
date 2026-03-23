from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
import anthropic

from db import get_db
from models.user import User
from models.meeting import Meeting, Summary
from core.config import settings
from core.security import get_current_user

router = APIRouter(prefix="/meetings", tags=["summary"])

client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)


@router.post("/{meeting_id}/summary")
async def generate_summary(
    meeting_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Meeting)
        .where(Meeting.id == meeting_id, Meeting.user_id == user.id)
        .options(selectinload(Meeting.transcripts), selectinload(Meeting.speakers), selectinload(Meeting.summary))
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="회의를 찾을 수 없습니다.")
    if not meeting.transcripts:
        raise HTTPException(status_code=400, detail="자막 데이터가 없습니다.")

    speaker_map = {s.id: s.name for s in meeting.speakers}
    transcript_text = "\n".join(
        f"[{speaker_map.get(t.speaker_id, '알 수 없음')}] {t.text}"
        for t in sorted(meeting.transcripts, key=lambda x: x.timestamp)
    )

    prompt = f"""다음은 회의 자막 기록입니다. 청각장애인이 나중에 참고할 수 있도록 회의록을 작성해주세요.

## 회의 자막
{transcript_text}

## 작성 형식
1. **회의 요약** (3~5줄)
2. **주요 논의 사항** (항목별)
3. **결정 사항**
4. **액션 아이템** (담당자 포함, 있는 경우)

한국어로 작성해주세요."""

    message = await client.messages.create(
        model="claude-opus-4-5",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    summary_content = message.content[0].text

    if meeting.summary:
        meeting.summary.content = summary_content
    else:
        summary = Summary(meeting_id=meeting_id, content=summary_content)
        db.add(summary)

    await db.commit()
    return {"summary": summary_content}