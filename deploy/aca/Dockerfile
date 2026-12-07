FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/ACCHU04/TDI" \
      org.opencontainers.image.title="TrustDTI API" \
      org.opencontainers.image.description="Read-only TrustDTI FastAPI backend with baked runtime artifacts"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    HF_HOME=/app/.cache/huggingface \
    PORT=7860

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    libxrender1 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN useradd -m -u 1000 user

COPY requirements-space.txt /app/requirements-space.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements-space.txt

# Pre-cache frozen ChemBERTa and ESM-2 encoders so /scoring starts warm without network latency.
RUN mkdir -p /app/.cache/huggingface && chown -R user:user /app/.cache
USER user
RUN python -c "\
from transformers import AutoModel, AutoTokenizer; \
models = ('DeepChem/ChemBERTa-77M-MLM', 'facebook/esm2_t6_8M_UR50D'); \
[(AutoTokenizer.from_pretrained(m), AutoModel.from_pretrained(m)) for m in models]; \
print('Cached ChemBERTa and ESM-2 weights cleanly.')"

# The runtime must use the baked cache only; no Hugging Face network or token is needed.
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

USER root
COPY --chown=user:user api /app/api
COPY --chown=user:user src /app/src
COPY --chown=user:user scripts /app/scripts
COPY --chown=user:user entrypoint.py /app/entrypoint.py

# Runtime artifacts are allowlisted and baked into the image at build time.
COPY --chown=user:user data /app/data
COPY --chown=user:user models /app/models
COPY --chown=user:user outputs /app/outputs
COPY --chown=user:user reports /app/reports

USER user
EXPOSE 7860

CMD ["python", "/app/entrypoint.py"]
