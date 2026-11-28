FROM python:3.11-slim-bookworm
ENV MPLBACKEND=Agg MPLCONFIGDIR=/tmp/matplotlib PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py LICENSE README.md ./
COPY data/ ./data/
ENTRYPOINT ["python", "/app/floorplans.py"]
CMD ["--help"]
