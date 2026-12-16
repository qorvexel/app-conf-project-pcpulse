FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /service
RUN pip install --no-cache-dir "fastapi>=0.115,<1" "pydantic>=2.9,<3" \
    "uvicorn>=0.30,<1" "psycopg[binary]>=3.2,<4"
COPY prilozhenie_servera.py ./
COPY pcmonitor ./pcmonitor
COPY assets/katalog.sql ./assets/katalog.sql
COPY certs ./certs
EXPOSE 8000
CMD ["uvicorn", "prilozhenie_servera:app", "--host", "0.0.0.0", "--port", "8000"]
