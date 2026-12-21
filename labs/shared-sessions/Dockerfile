FROM python:3.12-slim
WORKDIR /app
COPY contract.json store.py ./
ENTRYPOINT ["python", "-B", "/app/store.py", "/state/session.db"]
