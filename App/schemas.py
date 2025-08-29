from pydantic import BaseModel, EmailStr
from typing import Optional, List


class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    email: EmailStr


class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    reply: str


class STTResponse(BaseModel):
    text: str
    language: Optional[str] = None


class TranslateTTSRequest(BaseModel):
    target_language: str
    voice: Optional[str] = "alloy"


class TranslateTTSResponse(BaseModel):
    language: str
    audio_mime_type: str


class VisionRequest(BaseModel):
    prompt: Optional[str] = "Describe the image."
    image_url: Optional[str] = None


class VisionResponse(BaseModel):
    result: str
