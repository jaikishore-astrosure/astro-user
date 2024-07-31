FROM python:3.11.3-alpine

RUN apk --no-cache add gcc g++ musl-dev jpeg-dev zlib-dev libffi-dev  pango-dev  mariadb-dev \
    fontconfig ttf-freefont font-noto terminus-font memcached \
    && fc-cache -f \
    && fc-list | sort

WORKDIR /app

RUN pip install --upgrade cython

RUN pip install --upgrade pip

COPY requirements.txt .

RUN pip install -r requirements.txt

COPY . .

#RUN chmod +x run_server.sh

RUN export DJANGO_SETTINGS_MODULE='astro_user_service.settings.uat'

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

#RUN ls -al /app

# removing `python manage.py migrate && ` from below command to ensure no automated accidental migrations at server.
#CMD ["sh", "-c", "gunicorn --workers=2 --threads=2 --bind 0.0.0.0:8000 --max-requests 350 --max-requests-jitter 70 kuremeds.wsgi:application"]

#CMD ["/app/run_server.sh"]

#CMD ["gunicorn", "--workers=5", "--threads=15", "--bind", "0.0.0.0:8000", "--max-requests", "350", "--max-requests-jitter", "70", "kuremeds.wsgi:application"]
