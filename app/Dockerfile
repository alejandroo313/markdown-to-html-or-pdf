FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends pandoc weasyprint \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py index.html ./
COPY modules/styles.css modules/template.html modules/mermaid.lua modules/link-normalize.lua ./modules/

EXPOSE 8000

CMD ["python", "app.py"]
