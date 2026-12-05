FROM rust:1.97-bookworm AS builder
WORKDIR /code
COPY services/trust-core/ ./
RUN cargo build --release --locked

FROM debian:bookworm-slim
RUN groupadd --system verichain && useradd --system --gid verichain verichain && \
    mkdir /data && chown verichain:verichain /data
COPY --from=builder /code/target/release/trust-core /usr/local/bin/trust-core
USER verichain
ENV CORE_BIND=0.0.0.0:8001 CORE_DB=/data/core.sqlite
EXPOSE 8001
ENTRYPOINT ["trust-core"]
