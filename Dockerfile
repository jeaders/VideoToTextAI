FROM python:3.11-slim

RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r backend-requirements.txt

EXPOSE 5000
ENV PORT=5000
CMD ["python", "app.py"]