FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# model embedding nằm sẵn trong image (khớp EMBED_MODEL mặc định của src/rag/knowledge_base)
ENV FASTEMBED_CACHE_PATH=/app/.cache/fastembed
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')"
COPY src src
COPY api api
COPY dashboard dashboard
COPY .streamlit .streamlit
COPY knowledge knowledge
COPY scripts scripts
COPY tests tests
COPY models/best_model models/best_model
COPY data/raw data/raw
COPY data/processed/test_predictions.csv data/processed/test_predictions.csv
COPY reports reports
