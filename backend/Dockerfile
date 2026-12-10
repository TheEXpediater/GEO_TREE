# MongoDB Database Tools (mongodump/mongorestore) are copied from the official server image so the
# Backup & Restore module (3.4.12) can snapshot the database without Docker socket access.
FROM mongo:7.0 AS mongodb_tools

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# INSTALL_AI=true adds the DINOv2 leaf-assessment runtime (CPU PyTorch, NumPy, Pillow,
# scikit-learn). compose.yaml sets it for the local backend; the default keeps the image lean.
ARG INSTALL_AI=false

COPY requirements.txt requirements-ai.txt requirements-ai-torch.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && if [ "$INSTALL_AI" = "true" ]; then pip install --no-cache-dir -r requirements-ai.txt -r requirements-ai-torch.txt; fi

COPY main.py .
COPY app ./app
# Operator utilities (e.g. scripts/bootstrap_admin.py for a production admin account).
COPY scripts ./scripts
# The built web administration (npm run build in ../web writes backend/web_dist). Optional: the
# bracket pattern copies nothing when it has not been built, and the API then serves no web pages.
COPY web_dis[t] ./web_dist/

# The tools are Go binaries that link the Kerberos libraries; both binaries and those libraries
# are copied together and reached only through the wrappers below (LD_LIBRARY_PATH is scoped).
COPY --from=mongodb_tools /usr/bin/mongodump /usr/bin/mongorestore /opt/mongodb-tools/bin/
COPY --from=mongodb_tools /usr/lib/x86_64-linux-gnu/libgssapi_krb5.so.* /usr/lib/x86_64-linux-gnu/libkrb5.so.* \
    /usr/lib/x86_64-linux-gnu/libk5crypto.so.* /usr/lib/x86_64-linux-gnu/libcom_err.so.* \
    /usr/lib/x86_64-linux-gnu/libkrb5support.so.* /usr/lib/x86_64-linux-gnu/libkeyutils.so.* \
    /opt/mongodb-tools/lib/
RUN printf '#!/bin/sh\nexport LD_LIBRARY_PATH=/opt/mongodb-tools/lib\nexec /opt/mongodb-tools/bin/mongodump "$@"\n' > /usr/local/bin/mongodump \
    && printf '#!/bin/sh\nexport LD_LIBRARY_PATH=/opt/mongodb-tools/lib\nexec /opt/mongodb-tools/bin/mongorestore "$@"\n' > /usr/local/bin/mongorestore \
    && chmod 0755 /usr/local/bin/mongodump /usr/local/bin/mongorestore

RUN useradd --create-home geotree \
    && mkdir -p /app/uploads/tree_images /app/ai_data /app/datasets/archives /app/local_console_data /app/backups \
    && chown -R geotree /app/uploads /app/ai_data /app/datasets /app/local_console_data /app/backups
USER geotree

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
