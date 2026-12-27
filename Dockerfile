FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . \
    && useradd --system app \
    && mkdir /data && chown app /data
USER app
ENV SPIKEPROOF_DB=/data/spikeproof.db
EXPOSE 8000
CMD ["uvicorn", "spikeproof.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
