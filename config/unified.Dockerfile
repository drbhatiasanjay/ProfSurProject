# syntax=docker/dockerfile:1
ARG BASE_IMAGE
FROM ${BASE_IMAGE}

WORKDIR /app

COPY unified-runtime-requirements.txt /tmp/unified-runtime-requirements.txt
RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
        "torch==2.10.0+cpu" "torchvision==0.25.0+cpu" \
    && python -m pip install --no-cache-dir -r /tmp/unified-runtime-requirements.txt \
    && python -c "import easyocr; import pyshacl; from docling.document_converter import DocumentConverter" \
    && docling-tools models download --quiet --output-dir /opt/docling-models \
        layout tableformer tableformerv2 easyocr \
        --easyocr-lang fr --easyocr-lang de --easyocr-lang es \
    && mkdir -p /root/.EasyOCR \
    && ln -s /opt/docling-models/EasyOcr /root/.EasyOCR/model \
    && test -s /root/.EasyOCR/model/craft_mlt_25k.pth \
    && test -s /root/.EasyOCR/model/latin_g2.pth

ENV DOCLING_ARTIFACTS_PATH=/opt/docling-models

RUN set -eu; \
    for app in /app/profsur_app /app/yash224_app; do \
        if [ -d "$app" ] && [ -n "$(find "$app" -type f \( -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' \) -print -quit)" ]; then \
            echo "Release base already contains an application SQLite database: $app" >&2; exit 1; \
        fi; \
    done
COPY profsur_app /app/profsur_app
COPY yash224_app /app/yash224_app
COPY --link databases/capital_structure.db /app/profsur_app/capital_structure.db
COPY --link databases/valuation.db /app/yash224_app/data/valuation.db
COPY version.json /app/version.json
COPY --chmod=0444 reviewed-evidence/ /app/reviewed-evidence/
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
