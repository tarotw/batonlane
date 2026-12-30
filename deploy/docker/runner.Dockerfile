# One image per agent: --build-arg AGENT_PACKAGE=@openai/codex or opencode-ai@1.19.6 or @anthropic-ai/claude-code
FROM node:22-slim
ARG AGENT_PACKAGE
RUN apt-get update && apt-get install -y --no-install-recommends python3 git ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && if [ -n "$AGENT_PACKAGE" ]; then npm install -g "$AGENT_PACKAGE"; fi \
 && useradd -u 10001 -m batonlane && mkdir /work && chown batonlane /work
COPY runner/batonlane_runner.py /opt/batonlane/batonlane_runner.py
COPY skill/batonlane-tickets /home/batonlane/.agents/skills/batonlane-tickets
RUN mkdir -p /home/batonlane/.claude/skills \
 && ln -s /home/batonlane/.agents/skills/batonlane-tickets /home/batonlane/.claude/skills/batonlane-tickets && chown -R batonlane /home/batonlane
USER 10001
ENV HOME=/home/batonlane BATONLANE_WORKDIR=/work
CMD ["python3", "/opt/batonlane/batonlane_runner.py"]
