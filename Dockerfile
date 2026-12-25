FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Save both models inside the image, so starting up needs no download.
ENV EMBED_CACHE=/opt/models
COPY spf/__init__.py spf/config.py spf/embeddings.py spf/rerank.py spf/
RUN python -c "from spf.embeddings import embed; from spf.rerank import rerank_scores; \
    embed(['warm up']); rerank_scores('warm up', ['warm up'])" && chmod -R a+rX /opt/models
ENV HF_HUB_OFFLINE=1

COPY . .
RUN chmod -R a+rX /app
USER nobody
# A host such as Render chooses the port. The proxy headers carry the visitor's address, which the rate limit needs.
CMD ["sh", "-c", "exec uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
