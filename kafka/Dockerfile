FROM python:3.12-slim
WORKDIR /service
RUN pip install --no-cache-dir 'aiokafka>=0.12,<1' 'fastapi>=0.115,<1' 'uvicorn>=0.30,<1'
COPY producer.py consumer.py ./
USER 65532:65532
