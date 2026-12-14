FROM python:3.11-slim
WORKDIR /app
RUN pip install telethon
COPY Bot.py .
EXPOSE 7860
CMD ["python", "Bot.py"]
