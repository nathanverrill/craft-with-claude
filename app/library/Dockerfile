# The library's search server: Python, SQLite and the MCP package, nothing else.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY library.py server.py ./
RUN useradd -m library && mkdir -p /data && chown library /data
USER library
ENV LIBRARY_ROOT=/corpus LIBRARY_DB=/data/library.sqlite \
    LIBRARY_PLUGINS_FILE=/claude-plugins/installed_plugins.json
EXPOSE 8765
CMD ["python", "server.py"]
