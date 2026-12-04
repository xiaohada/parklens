FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1
ENV MODEL_PATH=/app/models/nonmotor_yolov8m_best.onnx
ENV PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY models/nonmotor_yolov8m_best.onnx ./models/
RUN mkdir -p /app/data

EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
