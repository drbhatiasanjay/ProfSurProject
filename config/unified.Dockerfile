ARG REGION=us-east1
ARG PROJECT_ID=project-required
FROM ${REGION}-docker.pkg.dev/${PROJECT_ID}/cloud-run-source-deploy/profsur-yash224-unified-base:latest

WORKDIR /app

COPY unified-runtime-requirements.txt /tmp/unified-runtime-requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/unified-runtime-requirements.txt \
    && python -c "import pyshacl"

COPY profsur_app /app/profsur_app
COPY yash224_app /app/yash224_app
COPY version.json /app/version.json
COPY www /var/www
COPY nginx.conf /etc/nginx/sites-enabled/default
COPY start.sh /app/start.sh

RUN rm -f /etc/nginx/sites-enabled/default.bak /app/profsur_app/.streamlit/secrets*.toml && \
    sed -i 's/\r$//' /app/start.sh /etc/nginx/sites-enabled/default && \
    chmod +x /app/start.sh && \
    PYTHONPATH=/app/profsur_app python -c "import api.server" && \
    PYTHONPATH=/app/yash224_app python -c "import api.server"

EXPOSE 8080

CMD ["/bin/bash", "/app/start.sh"]
