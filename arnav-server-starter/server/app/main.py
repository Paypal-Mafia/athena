from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv()  # GEMINI_API_KEY 등 .env를 os.environ으로 — 아래 라우터/서비스 import보다 먼저 실행돼야 함

from .data_loader import DataStore
from .routers import data, query


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = DataStore.load()   # 참조 깨져 있으면 여기서 즉시 실패 (의도된 동작)
    yield


app = FastAPI(title="AR Nav Backend", lifespan=lifespan)
app.include_router(query.router)
app.include_router(data.router)


@app.get("/health")
def health():
    return {"ok": True}
