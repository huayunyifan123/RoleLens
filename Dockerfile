FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/data
RUN useradd -u 10001 -M app && mkdir /data && chown app:app /data
RUN pip install --no-cache-dir fastapi uvicorn "redis>=5,<6" "python-docx>=1.2,<2" "pypdf>=5,<10"
COPY semantic-requirements.txt ./
ARG NEURAL=0
RUN if [ "$NEURAL" = 1 ]; then pip install --no-cache-dir torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r semantic-requirements.txt; fi
RUN pip install --no-cache-dir "langgraph>=1,<2" "mcp>=1.12,<2" "PyJWT>=2.10,<3" prometheus-client httpx
COPY access.py pipeline.py platform_test.py workspace.html team.py pressure.py semantic.py vector_store.py server.py agents.py index.html style.css notetrace.js hybrid.js engine.js app.js ./
USER app
CMD ["sh","-ec","if [ \"$NT_NEURAL\" = 1 ]; then python semantic.py --prepare; fi; exec uvicorn team:app --host 0.0.0.0 --port 8787 --no-access-log --no-proxy-headers"]
