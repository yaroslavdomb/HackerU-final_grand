from fastapi import FastAPI
from src.routers.user import user_router
from src.routers.task import task_router

app = FastAPI()
app.include_router(user_router)
app.include_router(task_router)


@app.get("/")
async def root():
    return {"status": "999!!!!"}      # http://127.0.0.1:8000/