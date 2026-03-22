from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from agents.analyzer import analyze_code

app = FastAPI(title="Autonomous Debugging Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten this in production
    allow_methods=["*"],
    allow_headers=["*"],
)


class CodeRequest(BaseModel):
    code: str
    language: str = "python"


class DebugResponse(BaseModel):
    bugs: list[dict]
    explanation: str
    fixed_code: str
    agent_log: list[str]


@app.get("/")
def root():
    return {"status": "Debugging Agent is running 🚀"}


@app.post("/analyze", response_model=DebugResponse)
async def analyze(request: CodeRequest):
    if not request.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty.")
    
    result = await analyze_code(request.code, request.language)
    return result