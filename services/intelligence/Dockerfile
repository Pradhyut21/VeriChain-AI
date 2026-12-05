FROM python:3.12-slim-bookworm
WORKDIR /opt/verichain/services/intelligence
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 VC_DB=/data/intelligence.sqlite
COPY services/intelligence/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && \
    addgroup --system verichain && adduser --system --ingroup verichain verichain && \
    mkdir /data && chown verichain:verichain /data
COPY services/intelligence/verichain ./verichain
COPY benchmark/ /opt/verichain/benchmark/
USER verichain
EXPOSE 8000
CMD ["uvicorn","verichain.app:app","--host","0.0.0.0","--port","8000"]
