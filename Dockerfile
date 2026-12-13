FROM python:3.12-slim
WORKDIR /video
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY assets assets
COPY scripts scripts
COPY examples examples
ENTRYPOINT ["python","scripts/produce.py"]
CMD ["render","examples/zstu/job.json","output/zstu"]
