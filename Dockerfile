FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY config.json order.py ./
COPY frame_order ./frame_order
ENTRYPOINT ["python", "order.py"]
CMD ["/frames"]
