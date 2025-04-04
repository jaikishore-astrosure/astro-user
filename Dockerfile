FROM python:3.11.3-alpine

RUN apk --no-cache add gcc g++ musl-dev jpeg-dev zlib-dev libffi-dev  pango-dev  mariadb-dev \
    fontconfig ttf-freefont font-noto terminus-font memcached \
    && fc-cache -f \
    && fc-list | sort

WORKDIR /app

RUN pip install --upgrade cython

RUN pip install --upgrade pip

ENV DJANGO_SETTINGS_MODULE=astro_user_service.settings.prod

COPY requirements.txt .

RUN pip install -r requirements.txt

COPY . .

#RUN chmod +x run_server.sh

EXPOSE 8000

#CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# CMD ["gunicorn", "--workers=5", "--threads=15", "--bind", "0.0.0.0:8000", "--max-requests", "350", "--max-requests-jitter", "70", "astro_user_service.wsgi:application"]
CMD ["gunicorn", "astro_user_service.asgi:application", "--worker-class=uvicorn.workers.UvicornWorker", "--workers=4", "--worker-connections=1000", "--bind=0.0.0.0:8000", "--timeout=360", "--max-requests=350", "--max-requests-jitter=70", "--log-level=info", "--access-logfile=-", "--error-logfile=-"]

