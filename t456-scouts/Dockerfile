FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir streamlit==1.50.0
COPY scout_portal.py .
COPY static ./static
EXPOSE 8501
CMD ["streamlit","run","scout_portal.py","--server.address=0.0.0.0","--server.port=8501","--server.baseUrlPath=/scouts","--browser.gatherUsageStats=false","--server.enableStaticServing=true"]
