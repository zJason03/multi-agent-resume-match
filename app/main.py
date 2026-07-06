from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agents import SupervisorAgent
from app.config import PROJECT_ROOT, get_settings
from app.document_loader import extract_upload_text
from app.llm import LLMClient
from app.schemas import AnalyzeRequest, AnalyzeResponse, UploadResponse

FRONTEND_DIR = PROJECT_ROOT / "frontend"

settings = get_settings()
llm_client = LLMClient(settings)
supervisor = SupervisorAgent(llm_client)

app = FastAPI(
    title="Multi-Agent Resume Match Platform",
    description="多 Agent 简历优化与岗位匹配工作流平台",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

@app.get("/")
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")

@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "multi-agent-resume-match",
        "llm_enabled": settings.llm_enabled,
        "llm_configured": bool(settings.openai_api_key),
        "model": settings.openai_model,
    }



@app.post("/api/upload-resume", response_model=UploadResponse)
async def upload_resume(file: UploadFile = File(...)) -> UploadResponse:
    try:
        content = await extract_upload_text(file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"文件解析失败：{exc}") from exc

    if not content.strip():
        raise HTTPException(status_code=400, detail="文件内容为空或无法解析文本")
    return UploadResponse(filename=file.filename or "uploaded", content=content, length=len(content))

@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
    return supervisor.run(
        resume_text=request.resume_text,
        job_description=request.job_description,
        candidate_name=request.candidate_name,
        target_position=request.target_position,
        use_llm=request.use_llm,
    )


