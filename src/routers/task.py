from fastapi import APIRouter, HTTPException, FastAPI, status
from pydantic import BaseModel
from src.schemas.task import TaskCreateIn, TaskCreateOut

task_router = APIRouter(prefix="/tasks", tags=["tasks"])


# @task_router.post("/", response_model=TaskCreateOut, status_code=HTTP_201)
# def create_task(data:TaskCreateIn) -> TaskCreateOut:


    
#     return TaskCreateOut()