FROM python:3.12-slim
WORKDIR /app
COPY repair /usr/local/bin/repair
COPY lookups/ /opt/facts/
RUN chmod 755 /usr/local/bin/repair
