# syntax=docker/dockerfile:1
ARG BASE_IMAGE=profsur-unified-base:local
FROM ${BASE_IMAGE}

WORKDIR /app

ARG UNIFIED_LOCK_SHA256
ARG UNIFIED_MODELS_SHA256
RUN --network=none cd /opt/unified-base \
    && printf '%s  requirements.lock\n%s  models.json\n' "$UNIFIED_LOCK_SHA256" "$UNIFIED_MODELS_SHA256" \
        | sha256sum -c - \
    && test -s /opt/docling-models/EasyOcr/craft_mlt_25k.pth \
    && test -s /opt/docling-models/EasyOcr/latin_g2.pth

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
COPY --chmod=0444 reviewed-evidence/ /app/reviewed-evidence/
COPY www /var/www
COPY nginx.conf /etc/nginx/sites-enabled/default
COPY start.sh /app/start.sh

RUN --network=none rm -f /etc/nginx/sites-enabled/default.bak /app/profsur_app/.streamlit/secrets*.toml && \
    sed -i 's/\r$//' /app/start.sh /etc/nginx/sites-enabled/default && \
    chmod +x /app/start.sh && \
    PYTHONPATH=/app/profsur_app python -c "import api.server" && \
    PYTHONPATH=/app/yash224_app python -c "import api.server"

COPY --link version.json /app/version.json
EXPOSE 8080

CMD ["/bin/bash", "/app/start.sh"]
