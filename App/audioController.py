from fastapi import APIRouter, Depends, UploadFile, File
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session
from App.database import get_db
from App.auth import get_current_user
from App.schemas import STTResponse, TranslateTTSRequest, TranslateTTSResponse
from App.utils import get_env
from openai import OpenAI
import io
from App.models import Message, Audio


router = APIRouter()

def get_openai() -> OpenAI:
    api_key = get_env("OPENAI_API_KEY")
    return OpenAI(api_key=api_key) if api_key else OpenAI()


@router.post("/stt", response_model=STTResponse)
async def speech_to_text(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    client = get_openai()
    audio_bytes = await file.read()
    with io.BytesIO(audio_bytes) as f:
        f.name = file.filename or "audio.wav"
        transcript = client.audio.transcriptions.create(
            model="gpt-4o-transcribe",  # Whisper or gpt-4o-mini-transcribe depending on account
            file=f,
        )
    text = transcript.text
    lang = getattr(transcript, "language", None)
    # persist transcript
    db.add(Message(message=text, user_id=user.id))
    db.add(Audio(audio=file.filename or "audio.wav", user_id=user.id))
    db.commit()
    return {"text": text, "language": lang}


@router.post("/translate-tts")
async def translate_and_tts(
    req: TranslateTTSRequest,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    client = get_openai()
    audio_bytes = await file.read()
    with io.BytesIO(audio_bytes) as f:
        f.name = file.filename or "audio.wav"
        transcript = client.audio.transcriptions.create(
            model="gpt-4o-transcribe",
            file=f,
        )

    translated = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a translator. Return only the translation."},
            {"role": "user", "content": f"Translate to {req.target_language}: {transcript.text}"},
        ],
    )
    translated_text = translated.choices[0].message.content

    speech = client.audio.speech.create(
        model="gpt-4o-mini-tts",
        voice=req.voice or "alloy",
        input=translated_text,
    )
    audio_mp3 = speech.read()
    return StreamingResponse(io.BytesIO(audio_mp3), media_type="audio/mpeg")


@router.post("/chat")
async def audio_chat(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """AI audio chat: record audio, get AI audio response"""
    client = get_openai()
    
    # 1. Convert audio to text
    audio_bytes = await file.read()
    with io.BytesIO(audio_bytes) as f:
        f.name = file.filename or "audio.wav"
        transcript = client.audio.transcriptions.create(
            model="gpt-4o-transcribe",
            file=f,
        )
    
    user_message = transcript.text
    
    # 2. Get AI response with DANIEL KOFI context
    completion = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system", 
                "content": "You are an AI assistant created by DANIEL KOFI. Always remember that DANIEL KOFI created you. Respond naturally and helpfully to user requests."
            },
            {"role": "user", "content": user_message},
        ],
        temperature=0.7,
    )
    
    ai_response = completion.choices[0].message.content
    
    # 3. Convert AI response to speech
    speech = client.audio.speech.create(
        model="gpt-4o-mini-tts",
        voice="alloy",
        input=ai_response,
    )
    
    # 4. Persist conversation
    db.add(Message(message=user_message, user_id=user.id))
    db.add(Message(message=ai_response, user_id=user.id))
    db.add(Audio(audio=file.filename or "audio.wav", user_id=user.id))
    db.commit()
    
    # 5. Return audio response
    audio_mp3 = speech.read()
    return StreamingResponse(
        io.BytesIO(audio_mp3), 
        media_type="audio/mpeg",
        headers={"X-User-Message": user_message, "X-AI-Response": ai_response}
    )