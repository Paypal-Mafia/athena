from fastapi import APIRouter, Request

from ..schemas import QueryRequest
from ..services import nlu, nlu_fallback

router = APIRouter()


@router.post("/query")
def query(req: QueryRequest, request: Request):
    store = request.app.state.store
    result = nlu.handle(store, req.text, req.current_node)
    if result is None:
        result = nlu_fallback.handle(store, req.text, req.current_node)
    return result
