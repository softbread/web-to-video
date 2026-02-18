from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os

from app.api.routes import router, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    # Create output directories
    os.makedirs("output/videos", exist_ok=True)
    os.makedirs("output/audio", exist_ok=True)
    os.makedirs("output/music", exist_ok=True)
    yield


app = FastAPI(
    title="WebToVideo API",
    description="AI-powered web page to video conversion",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for video output
app.mount("/output", StaticFiles(directory="output"), name="output")

app.include_router(router, prefix="/api")


@app.get("/")
async def root():
    return {"message": "WebToVideo API", "docs": "/docs", "version": "1.0.0"}
