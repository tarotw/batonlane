# One image per agent: --build-arg AGENT_PACKAGE=@openai/codex or opencode-ai or @anthropic-ai/claude-code
FROM node:22-slim
ARG AGENT_PACKAGE
RUN apt-get update && apt-get install -y --no-install-recommends python3 git ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && if [ -n "$AGENT_PACKAGE" ]; then npm install -g "$AGENT_PACKAGE"; fi \
 && useradd -u 10001 -m batonworks && mkdir /work && chown batonworks /work
COPY runner/batonworks_runner.py /opt/batonworks/batonworks_runner.py
COPY skill/batonworks-tickets /home/batonworks/.agents/skills/batonworks-tickets
RUN mkdir -p /home/batonworks/.claude/skills \
 && ln -s /home/batonworks/.agents/skills/batonworks-tickets /home/batonworks/.claude/skills/batonworks-tickets && chown -R batonworks /home/batonworks
USER 10001
ENV HOME=/home/batonworks BATONWORKS_WORKDIR=/work
CMD ["python3", "/opt/batonworks/batonworks_runner.py"]
