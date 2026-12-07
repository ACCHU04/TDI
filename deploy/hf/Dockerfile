FROM python:3.12-slim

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

COPY requirements-space.txt /app/requirements-space.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements-space.txt

# Pre-cache frozen ChemBERTa and ESM-2 encoders so /scoring starts warm without network latency.
RUN mkdir -p /app/.cache/huggingface && python -c "\
from transformers import AutoModel, AutoTokenizer; \
for m in ('DeepChem/ChemBERTa-77M-MLM', 'facebook/esm2_t6_8M_UR50D'): \
    AutoTokenizer.from_pretrained(m); \
    AutoModel.from_pretrained(m); \
print('Cached ChemBERTa and ESM-2 weights cleanly.')"

COPY api /app/api
COPY src /app/src
COPY scripts /app/scripts
COPY entrypoint.py /app/entrypoint.py

RUN useradd -m -u 1000 user \
    && mkdir -p /app/data /app/models /app/outputs /app/reports \
    && chown -R user:user /app

USER user
EXPOSE 7860

CMD ["python", "/app/entrypoint.py"]
