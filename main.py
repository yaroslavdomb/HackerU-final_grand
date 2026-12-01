import logging
from fastapi import FastAPI

from src.core.logging_config import setup_logging
from src.routers.user import user_router
from src.routers.task import task_router
from src.routers.auth import auth_router

setup_logging(level=logging.DEBUG)

app = FastAPI()

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(task_router)

@app.get("/")
async def root():
    return {"status": "999!!!!"}      # http://127.0.0.1:8000/