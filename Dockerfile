FROM python:3.12-slim
WORKDIR /video
COPY requirements-daylight.txt .
RUN pip install --no-cache-dir -r requirements-daylight.txt \
    && python -m playwright install --with-deps chromium
COPY scripts scripts
COPY examples examples
COPY references references
ENTRYPOINT ["python", "scripts/daylight.py"]
