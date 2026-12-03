# Образ веб-додатку Notes App
# Базовий образ — офіційний легкий Python
FROM python:3.12-slim

# Не створювати .pyc і не буферизувати вивід (логи одразу видно в docker logs)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000

WORKDIR /app

# Спочатку лише залежності — цей шар кешується, поки requirements.txt не змінився
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Потім код додатку
COPY app.py .

# Запуск від непривілейованого користувача
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 5000

# Перевірка стану контейнера
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:5000/health').status==200 else 1)"

# Production-сервер Gunicorn, 2 воркери
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:5000", "app:app"]
