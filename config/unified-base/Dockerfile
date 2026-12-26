# syntax=docker/dockerfile:1
ARG PYTHON_IMAGE=docker.io/library/python@sha256:0601b079dbe4641570f9a6f8094aa12f927dca72f81bf7419fb32fd40184dbcb

FROM ${PYTHON_IMAGE} AS system
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean && \
    apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    nginx libgomp1 libglib2.0-0t64 fonts-dejavu-core

FROM ${PYTHON_IMAGE} AS python-deps
COPY build-requirements.lock /tmp/build-requirements.lock
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m venv /opt/unified-tools && \
    /opt/unified-tools/bin/pip install --disable-pip-version-check --require-hashes \
        --only-binary=:all: -r /tmp/build-requirements.lock
COPY requirements.lock /tmp/requirements.lock
RUN --mount=type=cache,target=/root/.cache/uv \
    python -m venv /opt/unified-venv && \
    UV_LINK_MODE=copy /opt/unified-tools/bin/uv pip install --python /opt/unified-venv/bin/python \
        --require-hashes --only-binary=:all: -r /tmp/requirements.lock && \
    /opt/unified-venv/bin/pip check

FROM scratch AS model_seed

FROM ${PYTHON_IMAGE} AS models
COPY models.json fetch_models.py /opt/unified-base/
RUN --mount=type=bind,from=model_seed,target=/model-seed \
    --mount=type=cache,target=/var/cache/unified-models,sharing=locked \
    python /opt/unified-base/fetch_models.py /opt/unified-base/models.json \
        /opt/docling-models /var/cache/unified-models /model-seed

FROM system
COPY --from=python-deps /opt/unified-venv /opt/unified-venv
COPY --from=models /opt/docling-models /opt/docling-models
COPY requirements.lock models.json smoke.py /opt/unified-base/
ENV PATH="/opt/unified-venv/bin:${PATH}" \
    DOCLING_ARTIFACTS_PATH=/opt/docling-models \
    TIKTOKEN_CACHE_DIR=/opt/docling-models/tiktoken \
    HF_HUB_OFFLINE=1 \
    PYTHONDONTWRITEBYTECODE=1
RUN mkdir -p /root/.EasyOCR /app /var/www && \
    ln -s /opt/docling-models/EasyOcr /root/.EasyOCR/model && \
    rm -f /etc/nginx/sites-enabled/default && \
    cd /opt/unified-base && sha256sum requirements.lock models.json > inputs.sha256
LABEL org.profsur.unified-base="1"
WORKDIR /app
