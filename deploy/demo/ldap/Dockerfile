FROM debian:trixie-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends slapd && rm -rf /var/lib/apt/lists/*
COPY . /demo
EXPOSE 389
CMD ["/demo/start.sh", "/tmp/ldap", "ldap://0.0.0.0:389"]
