"""API chấm điểm PD. Chạy từ thư mục gốc: uvicorn api.main:app"""
import json
import logging
import os
import sys
from pathlib import Path
from typing import Annotated, Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)   # src/data/load_data tìm thư mục gốc từ thư mục đang chạy

from fastapi import FastAPI, HTTPException, Path as PathParam  # noqa: E402
from fastapi.encoders import jsonable_encoder  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import JSONResponse, Response  # noqa: E402
from pydantic import BaseModel, Field, StringConstraints  # noqa: E402

from api.nbload import load_src  # noqa: E402

S = load_src()
CustomerInput, ScoreResult = S["CustomerInput"], S["ScoreResult"]
engine = S["get_engine"]()   # DATABASE_URL đọc lúc nạp module
reader_engine = S["get_engine"](S["READONLY_DATABASE_URL"])   # role chỉ đọc cho tool run_sql của agent
llm_client = S["get_llm_client"]()   # None nếu LLM_DISABLED=1 hoặc thiếu credentials
app = FastAPI(title="Credit risk scoring API")
log = logging.getLogger(__name__)


def llm_api_error(request, exc):
    log.warning("Gemini API lỗi: %s: %s", type(exc).__name__, exc)
    # mã và trạng thái (vd 429 RESOURCE_EXHAUSTED, 400 INVALID_ARGUMENT) để phân biệt hết quota với key/model sai
    info = " ".join(str(x) for x in (type(exc).__name__, getattr(exc, "code", None), getattr(exc, "status", None)) if x)
    return JSONResponse(status_code=503, content={"detail": f"Gemini API đang lỗi, thử lại sau. ({info})"})


for exc_cls in S["LLM_ERRORS"]:   # lỗi API Gemini và lỗi mạng
    app.add_exception_handler(exc_cls, llm_api_error)


@app.exception_handler(RequestValidationError)
def invalid_input(request, exc):
    # mặc định FastAPI chép dữ liệu sai vào lỗi 422; surrogate lẻ hay NaN trong đó không ghi ra JSON được nên thành 500
    errors = [{k: v for k, v in e.items() if k != "input"} for e in exc.errors()]
    return Response(json.dumps({"detail": jsonable_encoder(errors)}), status_code=422, media_type="application/json")


DbId = Annotated[int, PathParam(ge=1, le=2**31 - 1)]   # cột INTEGER của Postgres; lớn hơn thì DB báo lỗi (500)


class AskInput(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatInput(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    history: list[Turn] = Field(default_factory=list, max_length=20)


def _or_404(fn, *args):
    try:
        return fn(engine, *args)
    except LookupError as e:
        raise HTTPException(404, str(e))


@app.get("/health")
def health():
    return {"status": "ok", "model_version": S["model_version"]()}


@app.get("/clients/{client_id}")
def get_client(client_id: DbId):
    df = S["read_clients"](engine, [client_id])
    if df.empty:
        raise HTTPException(404, f"Không có khách hàng {client_id}")
    return {"id": client_id, **df.drop(columns=["sex", "default"]).iloc[0].astype(object).to_dict()}


@app.post("/score", response_model=ScoreResult)
def post_score(data: CustomerInput):
    return S["score_input"](engine, data)


@app.post("/clients/{client_id}/score", response_model=ScoreResult)
def post_client_score(client_id: DbId):
    return _or_404(S["score_client"], client_id)


@app.get("/predictions/{prediction_id}")
def get_prediction(prediction_id: DbId):
    return _or_404(S["get_prediction"], prediction_id)


@app.post("/predictions/{prediction_id}/explain")
def post_explain(prediction_id: DbId):
    return _or_404(S["explain_prediction"], prediction_id, llm_client)


@app.post("/kb/ask")
def post_kb_ask(body: AskInput):
    return S["answer_question"](engine, body.question, llm_client)


@app.post("/agent/chat")
def post_agent_chat(body: ChatInput):
    if llm_client is None:
        raise HTTPException(503, detail="Agent cần Gemini API (đặt GEMINI_API_KEY).")
    return S["run_agent"](engine, reader_engine, llm_client, body.message, [t.model_dump() for t in body.history])
