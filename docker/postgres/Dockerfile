# Keep the PostgreSQL 18 Alpine ABI and existing cluster format.
FROM postgres:18-alpine AS extension
ARG PGVECTOR_VERSION=0.8.2
RUN apk add --no-cache build-base curl ca-certificates \
    && mkdir -p /tmp/pgvector \
    && curl --fail --silent --show-error --location "https://codeload.github.com/pgvector/pgvector/tar.gz/refs/tags/v${PGVECTOR_VERSION}" | tar -xz --strip-components=1 -C /tmp/pgvector \
    && make -C /tmp/pgvector OPTFLAGS="" with_llvm=no \
    && make -C /tmp/pgvector install with_llvm=no
FROM postgres:18-alpine
COPY --from=extension /usr/local/lib/postgresql/vector.so /usr/local/lib/postgresql/vector.so
COPY --from=extension /usr/local/share/postgresql/extension/vector* /usr/local/share/postgresql/extension/
