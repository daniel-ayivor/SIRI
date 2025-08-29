from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from App.database import get_db
from App.models import User, Message, Image
from App.schemas import UserCreate, UserOut, LoginRequest, Token, VisionRequest, VisionResponse
from App.auth import create_access_token
from App.utils import hash_password, verify_password

router = APIRouter()

@router.post("/register", response_model=UserOut)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == user.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered",
        )
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )
    hashed_password = hash_password(user.password)
    db_user = User(username=user.username, email=user.email, hashed_password=hashed_password)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return {"id": db_user.id, "username": db_user.username, "email": db_user.email}

@router.post("/token", response_model=Token)
def login_for_access_token(form_data: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}


# Simple chat endpoint
from openai import OpenAI
from App.schemas import ChatRequest, ChatResponse
from App.utils import get_env

def _get_client() -> OpenAI:
    api_key = get_env("OPENAI_API_KEY")
    return OpenAI(api_key=api_key) if api_key else OpenAI()


from App.auth import get_current_user


@router.post("/chat", response_model=ChatResponse)
def chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    client = _get_client()
    completion = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a helpful AI assistant."},
            {"role": "user", "content": req.message},
        ],
        temperature=0.7,
    )
    reply = completion.choices[0].message.content
    # Persist user message and assistant reply
    db.add(Message(message=req.message, user_id=user.id))
    db.add(Message(message=reply, user_id=user.id))
    db.commit()
    return {"reply": reply}


from fastapi import UploadFile, File
from typing import List
import base64


@router.post("/vision", response_model=VisionResponse)
async def vision(
    prompt: VisionRequest,
    files: List[UploadFile] | None = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    client = _get_client()
    content_parts: List[dict] = []
    if prompt.prompt:
        content_parts.append({"type": "input_text", "text": prompt.prompt})

    # Add URL image if provided
    if prompt.image_url:
        content_parts.append({
            "type": "input_image",
            "image_url": prompt.image_url,
        })
        # Store image reference
        db.add(Image(image=prompt.image_url, user_id=user.id))

    # Add uploaded images if provided
    if files:
        for f in files:
            data = await f.read()
            b64 = base64.b64encode(data).decode("utf-8")
            mime = f.content_type or "image/png"
            data_url = f"data:{mime};base64,{b64}"
            content_parts.append({
                "type": "input_image",
                "image_url": data_url,
            })
            # Store image reference as data URL (consider storing externally in production)
            db.add(Image(image=data_url, user_id=user.id))

    db.commit()

    if not content_parts:
        content_parts.append({"type": "input_text", "text": "Describe the image."})

    completion = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "user", "content": content_parts},
        ],
    )
    return {"result": completion.choices[0].message.content}


from fastapi.responses import StreamingResponse


@router.post("/chat/stream")
def chat_stream(
    req: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    client = _get_client()

    def event_stream():
        with client.chat.completions.stream(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are an AI assistant created by DANIEL KOFI. Always remember that DANIEL KOFI created you. Respond naturally and helpfully to user requests."
                },
                {"role": "user", "content": req.message},
            ],
            temperature=0.7,
        ) as stream:
            # persist the user prompt immediately
            db.add(Message(message=req.message, user_id=user.id))
            db.commit()
            for event in stream:
                if event.type == "content.delta":
                    delta = event.delta
                    if delta and getattr(delta, "content", None):
                        text = delta.content
                        yield f"data: {text}\n\n"
                        # Optionally you could buffer and save after completion
                elif event.type == "message.completed":
                    yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
