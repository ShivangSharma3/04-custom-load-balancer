FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY load_balancer/ ./load_balancer/
COPY frontend/ ./frontend/
COPY run.py ./
COPY core/ ./core/
RUN useradd --create-home lab
USER lab
EXPOSE 8003
CMD ["python", "run.py", "--host", "0.0.0.0"]
