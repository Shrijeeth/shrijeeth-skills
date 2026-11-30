FROM python:3.12-slim
RUN apt-get update && apt-get install -y wkhtmltopdf
WORKDIR /srv
COPY . .
RUN pip install -r requirements.txt
CMD sh -c "python manage.py migrate && gunicorn -b 0.0.0.0:8000 invoicer.web:app"
