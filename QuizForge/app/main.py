from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from .database import Base, engine
from .routers.web import router

Base.metadata.create_all(bind=engine)
app = FastAPI(title="QuizForge", description="Редактор и игровой движок викторин на основе источников")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(router)
