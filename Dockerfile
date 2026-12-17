FROM python:3.12-slim

WORKDIR /app
COPY requirements-web.txt .
RUN pip install --no-cache-dir -r requirements-web.txt
COPY login.py share.py places.py site.py ./
COPY map ./map
ENV PORT=8080
EXPOSE 8080
CMD ["python", "site.py"]
