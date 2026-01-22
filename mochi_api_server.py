#!/usr/bin/env python3
"""
Mochi API Server - 셀프 호스팅 Text-to-Video
"""

import os
import uuid
import asyncio
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header, BackgroundTasks
from pydantic import BaseModel
import cloudinary
import cloudinary.uploader

# ============================================================
# 설정
# ============================================================
API_TOKEN = os.getenv("MOCHI_API_TOKEN", "your-secret-token-here")  # 너가 정하는 토큰
CLOUDINARY_URL = os.getenv("CLOUDINARY_URL")  # cloudinary://key:secret@cloud_name

# Cloudinary 설정
if CLOUDINARY_URL:
    cloudinary.config(cloudinary_url=CLOUDINARY_URL)

app = FastAPI(title="Mochi API", version="1.0")

# 작업 상태 저장
tasks_db = {}


class GenerateRequest(BaseModel):
    prompt: str
    duration: int = 5  # 초
    aspect_ratio: str = "9:16"


class TaskResponse(BaseModel):
    task_id: str
    status: str
    video_url: str = None


# ============================================================
# 토큰 인��
# ============================================================
def verify_token(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(401, "Missing Authorization header")
    
    token = authorization.replace("Bearer ", "")
    if token != API_TOKEN:
        raise HTTPException(403, "Invalid token")
    return True


# ============================================================
# Mochi 영상 생성 (백그라운드)
# ============================================================
async def generate_video_task(task_id: str, prompt: str, duration: int):
    """백그라운드에서 영상 생성"""
    try:
        tasks_db[task_id]["status"] = "processing"
        
        output_path = f"/tmp/{task_id}.mp4"
        
        # Mochi CLI 호출 (실제 경로에 맞게 수정)
        cmd = f"""
        cd /path/to/mochi && \
        python demos/cli.py \
            --prompt "{prompt}" \
            --output {output_path} \
            --duration {duration} \
            --height 1280 \
            --width 720
        """
        
        process = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            tasks_db[task_id]["status"] = "failed"
            tasks_db[task_id]["error"] = stderr.decode()[:500]
            return
        
        # Cloudinary에 업로드
        if CLOUDINARY_URL and Path(output_path).exists():
            result = cloudinary.uploader.upload(
                output_path,
                resource_type="video",
                folder="mochi_videos",
                public_id=task_id
            )
            video_url = result["secure_url"]
        else: 
            # 로컬 URL (테스트용)
            video_url = f"http://your-server.com/videos/{task_id}.mp4"
        
        tasks_db[task_id]["status"] = "completed"
        tasks_db[task_id]["video_url"] = video_url
        
        # 임시 파일 삭제
        if Path(output_path).exists():
            os.remove(output_path)
            
    except Exception as e: 
        tasks_db[task_id]["status"] = "failed"
        tasks_db[task_id]["error"] = str(e)[:500]


# ============================================================
# API 엔드포인트
# ============================================================
@app.get("/health")
async def health():
    return {"status": "ok", "service": "mochi-api"}


@app.post("/generate", response_model=TaskResponse)
async def generate(
    request: GenerateRequest,
    background_tasks: BackgroundTasks,
    authorization: str = Header(None)
):
    """영상 생성 시작"""
    verify_token(authorization)
    
    task_id = str(uuid.uuid4())
    tasks_db[task_id] = {
        "status": "queued",
        "prompt": request.prompt,
        "video_url": None
    }
    
    # 백그라운드에서 생성
    background_tasks.add_task(
        generate_video_task,
        task_id,
        request.prompt,
        request.duration
    )
    
    return TaskResponse(task_id=task_id, status="queued")


@app.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str, authorization: str = Header(None)):
    """작업 상태 조회"""
    verify_token(authorization)
    
    if task_id not in tasks_db:
        raise HTTPException(404, "Task not found")
    
    task = tasks_db[task_id]
    return TaskResponse(
        task_id=task_id,
        status=task["status"],
        video_url=task.get("video_url")
    )


if __name__ == "__main__": 
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
