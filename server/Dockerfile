FROM python:3.13-slim
RUN pip install --no-cache-dir pillow opencv-python-headless==5.1.0.95
COPY server.py yunet.onnx /app/
ENV HOST=0.0.0.0 PORT=8099 SECONDS_PER_PHOTO=20 PYTHONUNBUFFERED=1 OPENCV_LOG_LEVEL=ERROR
EXPOSE 8099
CMD ["python", "/app/server.py"]
