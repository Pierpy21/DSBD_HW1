# The base image: Debian with Python 3.11
FROM python:3.11-slim

# The directory where the next instructions and the service run
WORKDIR /app

# The list of packages, then the packages
COPY requirements.txt .
RUN pip install -r requirements.txt

# The code of the service
COPY app/ app/

# The process that the container starts
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]
