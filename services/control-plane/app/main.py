
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from app.db.db import Base, engine
from app.api.routes import health, findings, approvals, agents
from app.llm.router import router as llm_router

app = FastAPI(title="SRE Copilot Control Plane")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
)

# Create DB schema on startup if not present
Base.metadata.create_all(bind=engine)

templates = Jinja2Templates(directory="app/ui/templates")
app.mount("/static", StaticFiles(directory="app/ui/static"), name="static")

@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/metrics")
async def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

# API routers
app.include_router(health.router, prefix="/api")
app.include_router(findings.router, prefix="/api")
app.include_router(approvals.router, prefix="/api")
app.include_router(agents.router, prefix="/api")
app.include_router(llm_router, prefix="/api")
