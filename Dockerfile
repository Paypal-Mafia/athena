FROM python:3.11-slim

WORKDIR /repo

# app 코드와 데이터가 서로 다른 디렉토리(sibling)에 있으므로 둘 다 복사해서
# server/app/data_loader.py가 기대하는 상대 경로(../../data)를 그대로 맞춘다.
COPY arnav-server-starter/server ./server
COPY arnav-server-starter/data ./data

WORKDIR /repo/server
RUN pip install --no-cache-dir -e .

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
