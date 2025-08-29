from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from App.routes import router as auth_router
from App.database import create_table
from App.audioController import router as audio_router

app = FastAPI(title="AI Assistant Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(audio_router, prefix="/audio", tags=["audio"])

@app.on_event("startup")
def on_startup():
    create_table()

