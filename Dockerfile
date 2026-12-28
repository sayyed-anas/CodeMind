FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home codemind && mkdir -p data && chown codemind:codemind data
ENV HOST=0.0.0.0 PORT=8000
USER codemind
EXPOSE 8000
CMD ["python","run.py"]
