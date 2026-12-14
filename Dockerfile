FROM python:3.11-slim
WORKDIR /app
RUN pip install telethon
COPY Bot.py .
CMD ["python", "Bot.py"]
