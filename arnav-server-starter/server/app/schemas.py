from pydantic import BaseModel


class QueryRequest(BaseModel):
    text: str
    current_node: int | None = None   # 최근접 시설 질의 시 클라이언트가 전달 (선택)
