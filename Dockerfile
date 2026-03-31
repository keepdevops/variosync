# =============================================================================
# Stage 1: Builder – heavy dependencies, compilation, pip installs
# =============================================================================
FROM python:3.12-slim AS builder

WORKDIR /app

# Install build-time system dependencies (removed in final stage)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libblas-dev \
    liblapack-dev \
    libatlas-base-dev \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip and install wheel first (helps with faster/no-cache builds)
RUN pip install --no-cache-dir --upgrade pip wheel setuptools

# Copy only dependency files first → maximizes cache reuse
COPY requirements.txt .

# Install all Python dependencies into a clean location
# We use --target to make copying easier later
RUN pip install --no-cache-dir --target=/install -r requirements.txt

# Install NiceGUI + visualization stack explicitly (in case not all in requirements.txt)
RUN pip install --no-cache-dir --target=/install \
    nicegui>=1.4.6 \
    pandas \
    pyarrow \
    plotly \
    matplotlib \
    altair>=5.4.0 \
    highcharts-core>=1.10.0 \
    pyecharts>=2.0.0

# Optional: pre-compile .py → .pyc files (can reduce startup time slightly)
# Note: NiceGUI itself benefits little, but your custom code might
RUN python -m compileall -f -q /install || true

# =============================================================================
# Stage 2: Runtime – minimal image for production / Render
# =============================================================================
FROM python:3.12-slim

# Create non-root user (good security practice on Render / cloud platforms)
RUN useradd --create-home --shell /bin/bash appuser

WORKDIR /app

# Copy only the installed Python packages from builder
COPY --from=builder /install /usr/local/lib/python3.12/site-packages

# Also copy any installed binaries/scripts (e.g. nicegui, uvicorn if used)
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy your application code
COPY --chown=appuser:appuser . .

# If you have a dedicated static folder with assets (images, css, js…)
COPY --chown=appuser:appuser static/ /app/static/

# Fix permissions (especially important if matplotlib tries to write cache)
RUN mkdir -p /app/.cache/matplotlib \
    && chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose NiceGUI default port (or whatever you use)
EXPOSE 8080

# Use exec form for proper signal handling
# Adjust according to how you start NiceGUI in your main file
# Common patterns:
#   1. ui.run() directly → python main.py
#   2. With reload in dev → but in prod usually without
#   3. Behind uvicorn if you use fastapi integration
CMD ["python", "main.py"]

# Alternative if you wrap it in uvicorn:
# CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]

# Alternative minimal NiceGUI start (if ui.run(...) is in main.py):
# CMD ["python", "main.py"]
