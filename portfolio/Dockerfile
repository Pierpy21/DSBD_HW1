FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY portfolio/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY proto/ proto/
RUN python -m grpc_tools.protoc -I proto --python_out=. --grpc_python_out=. proto/portfolio.proto
COPY portfolio/app/ app/

# REST on 8004, gRPC on 50051
EXPOSE 8004 50051

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004"]
