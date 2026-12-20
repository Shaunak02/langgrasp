FROM ghcr.io/astral-sh/uv:0.14.0 AS uv

FROM python:3.12-slim-bookworm
COPY --from=uv /uv /usr/local/bin/uv

# Mesa software rendering through EGL, no GPU or display needed.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libegl1 libgl1 libgl1-mesa-dri libgles2 \
    && rm -rf /var/lib/apt/lists/*

ENV MUJOCO_GL=egl \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app
# For the vision and language models: --build-arg EXTRAS="--extra perception --extra viz"
ARG EXTRAS=""
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project $EXTRAS

COPY README.md LICENSE ./
COPY src ./src
COPY configs ./configs
COPY assets/download.py ./assets/
RUN uv sync --locked --no-dev $EXTRAS

# The models are not part of the image: mount a folder or run assets/download.py in the container.
ENV PATH="/app/.venv/bin:$PATH"
ENTRYPOINT ["langgrasp"]
CMD ["--help"]
