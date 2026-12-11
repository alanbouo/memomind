FROM python:3.12-slim
# The model compiles itself at start-up and needs a C compiler for that.
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
ENV HF_HOME=/models PYTHONWARNINGS=ignore PYTHONUNBUFFERED=1
WORKDIR /app
COPY app.py ./
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
