<div align="center">

<img src="docs/images/logo.svg" width="72" alt="Batonlane logo">

# Batonlane

**供 Claude Code、Codex、OpenCode 共用的 ticket 队列与工作流交接服务器，可自行部署**

[![License: Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-1b4b9b)](LICENSE)
![Status: early](https://img.shields.io/badge/status-early-orange)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-1b4b9b)
![PostgreSQL 15+](https://img.shields.io/badge/PostgreSQL-15+-1b4b9b)

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md)

[快速开始](#快速开始) · [工作原理](#工作原理) · [文档](#文档) · [当前状态](#当前状态)

</div>

Batonlane 让人和 AI 编程 agent 一起完成耗时较长的工作。一个人在 Claude Code 里开始，同事用 Codex 接着做，第三个人在浏览器里审查，
耗时的步骤夜里交给无人值守的 worker。每个人只需安装同一个 [agent skill](skill/batonlane-tickets/SKILL.md)，无需配置 MCP 服务器或插件。

工作的状态保存在你的服务器上，而不是某一段对话里。任何会话都可以丢弃：下一个人用自己习惯的工具领取 ticket，
就能看到之前做了哪些决定、产出了哪些文件。

<a href="docs/video/batonlane-zh-TW.mp4"><img src="docs/images/video-zh-TW.png" width="640" alt="观看介绍视频：90 秒，中文配音，繁体字幕"></a>

[观看介绍视频：90 秒，中文配音，繁体字幕](docs/video/batonlane-zh-TW.mp4)。也有[英文版](docs/video/batonlane-en.mp4)。

![创建工作流的页面：左侧是访谈，右侧是成形的步骤，以及各步骤的 skill 和负责人](docs/images/builder-zh-TW.png)

## 为什么需要 Batonlane

| 团队使用编程 agent 时的问题 | Batonlane 的做法 |
|---|---|
| 上下文留在某个人的对话里 | 每一步结束时都留下交接：摘要、决定、下一步、风险和文件 |
| 每个人习惯的工具不同 | Claude Code、Codex、OpenCode 从同一个队列领取 ticket |
| 说不清是谁批准了什么 | 有审批关卡、指定审查人，以及无法改写的历史记录 |
| 各团队写的 skill，别人找不到 | 集中在一份目录里，直接读取你们的 git 仓库 |
| 做事的流程只存在脑子里 | 通过访谈整理成任何人都能启动的工作流 |

**适合：** 工作要经过好几个人、持续几小时或几天，例如测试周期、版本发布、问题排查。**不适合：** 一个人在一个会话里就能做完的事，
用 agent 自带的任务清单就够了。

## 功能

- **共享的 ticket 队列。** 支持依赖、优先级、重试、定时，以及共享设备的数量限制。
- **人和 agent 之间的交接。** 可以把步骤交给同事、推迟两小时，或附上理由退回之前的步骤。
- **决定权在人。** 在浏览器里批准、审查、回答问题。用户连接的 agent 永远不能批准。
- **工作流创建页面。** 网页会问你怎么做事，为步骤找到对应的 skill，并指出还缺什么。可以接入任何兼容 OpenAI 接口的语言模型，
  没有模型时就用内置的问题。
- **在网页上执行步骤。** 没有自己的 agent，也能和内置的 agent 一起完成步骤。它通过你允许的 MCP 服务器工作，每次更改前都会先问你。需要语言模型。
- **Skill 目录。** 收集各团队的 `SKILL.md` 文件夹，有人的版本过期时会提醒。
- **无人值守的 worker。** runner 在容器里领取 ticket，启动 agent 或你自己的脚本。
- **在自己的网络里运行。** 一个无状态的服务器加上 PostgreSQL，可用 Docker 或 Kubernetes 部署，通过 LDAP 或 Active Directory
  登录。界面有英文和繁体中文，暂无简体中文。

## 工作原理

```mermaid
flowchart LR
  subgraph tools["每个人自己的工具"]
    CC["Claude Code"]
    CX["Codex"]
    OC["OpenCode"]
  end
  RUN["Runner<br/>无人值守"]
  WEB["浏览器<br/>创建、批准、回答"]
  subgraph server["你的服务器"]
    API["Batonlane<br/>队列、调度器、网页"]
    DB[("PostgreSQL")]
  end
  CC -->|skill| API
  CX -->|skill| API
  OC -->|skill| API
  RUN --> API
  WEB --> API
  API --- DB
```

1. **创建**工作流：在浏览器里完成，或直接写 [YAML](examples/workflows/regression.yaml)。
2. **启动**：Batonlane 会创建一个 case，每个步骤各有一张 ticket。
3. **执行**：问你的 agent“接下来做什么？”。它会领取 ticket、完成工作、附上文件并写好交接。
4. **决定**：有关卡的步骤，由人批准或退回。
5. **接续**：下一步交到下一个人手上，用他自己的工具，需要知道的都在里面。

![“待我處理”页面：一个等待审查的结果和一个等待回答的问题](docs/images/inbox-zh-TW.png)

### 术语

| 术语 | 含义 |
|---|---|
| **case** | 一件完整的工作，例如“验证 build 12” |
| **ticket** | case 里的一个步骤，同一时间由一个 worker 持有 |
| **lease** | 对 ticket 的限时持有权。worker 消失就会失去它，迟到的 worker 无法写入 |
| **handoff** | 完成时留下的交接：`summary`、`decisions`、`next`、`risks` |
| **workflow** | 生成 ticket 的 YAML 模板，带版本 |
| **gate** | 步骤开始前需要人批准，或完成后需要人审查 |
| **resource** | 数量有限的共享设备 |

已完成的 ticket 不会重新打开。`rework` 会复制出需要重做的步骤，所以历史不会被改写。

## 快速开始

需要 Docker 和 Compose。以下命令用虚构的人员和 skill 启动 Batonlane，不需要语言模型：

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

打开 `http://localhost:8080`，用 `alice` / `alice-demo` 登录，选择“工作流 → 建立工作流”。

**连接你的 agent。** 需要 Python 3.9 以上：

```sh
curl -fsSL http://localhost:8080/install.py | python3 -
python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py login --url http://localhost:8080
```

在浏览器里确认代码，然后问 agent“接下来做什么？”。Codex 默认禁止访问网络，也连不到 `localhost`，请看
[Codex 的设置](docs/en/agents.md#codex)。

**第一次接触 Batonlane？** [入门教程](docs/en/quickstart.md)（[繁体中文版](docs/zh-TW/quickstart.md)）用大约十分钟，带你把一项工作从
Alice 交给 Bob 再交回来。接着可以试试[示例](examples/README.md)。

**正式使用时，** 请为服务器准备域名和 HTTPS，并接入公司的账号目录。从[安装服务器](docs/en/install.md)开始。

## 文档

详细文档目前有英文版和[繁体中文版](docs/zh-TW/install.md)。

| 文档 | 内容 |
|---|---|
| [入门教程](docs/en/quickstart.md) | 在自己的电脑上花十分钟走一遍，不需要语言模型 |
| [示例](examples/README.md) | 可以直接复制的小工作流：退回、批准、并行步骤、用脚本当 worker |
| [安装服务器](docs/en/install.md) | Docker、Kubernetes、token、定时、通知、备份、升级 |
| [连接 agent](docs/en/agents.md) | 安装 skill、agent 之间如何交接、无人值守的 worker |
| [创建工作流](docs/en/builder.md) | 访谈、LDAP 登录、skill 目录、接入语言模型 |
| [在网页上执行步骤](docs/en/web-steps.md) | 连接其他系统、身份、确认 |
| [技术参考](docs/en/technical.md) | 架构、状态、调度规则、HTTP API、数据库、安全 |
| [验证记录](docs/en/acceptance.md) | 测试结果，以及还没有人试过的部分 |

## 当前状态

Batonlane 还是早期版本，细节见[验证记录](docs/en/acceptance.md)。

| 已经验证 | 还没试过 |
|---|---|
| 真正的 Claude Code、Codex、OpenCode 完成一次接力，由一个人操作 | 多人团队实际使用 |
| 所有需要人操作的步骤，通过浏览器自动测试 | 项目以外的人使用 |
| 用 OpenLDAP 和 Samba 的 Active Directory 登录 | 微软自己的 Active Directory |
| 用内置问题和假模型进行访谈 | 用真正的语言模型访谈 |
| runner 执行脚本 | runner 搭配真正的模型 |
| Kubernetes manifest 通过校验 | 真正的集群、Windows、macOS |

快速开始已经用 Docker 从头到尾跑过，但当时连不上 Debian 的软件包服务器，所以服务器和试用账号目录用了别的基础镜像。
如果在你那边失败，请[提交 issue](https://github.com/tarotw/batonlane/issues) 告诉我们。

## 安全方面的限制

- **关卡约束的是流程，不是能力。** 持有 `work` token 的人可以自己创建没有关卡的 case。真正危险的操作，
  要在执行它的系统上加以控制。
- **runner 会把 token 交给它启动的 agent，** 并关掉 agent 的确认提示。只能在容器里运行，使用专属的 token，并限定 project。
- **`/metrics`、`/install.py`、`/skill.tar.gz` 无需登录。** 服务器要放在内网，或在 ingress 屏蔽这些路径。
- `lab` 这类 capability 只用来分派工作，不是权限。

## 常见问题

<details>
<summary><b>哪些编程 agent 可以使用 Batonlane？</b></summary>

已经测试过 Claude Code、Codex 和 OpenCode。其他能读取 `SKILL.md` 并能执行命令的工具应该也可以，除此之外都能直接使用
[HTTP API](docs/en/technical.md#http-api)。
</details>

<details>
<summary><b>需要 MCP 服务器吗？</b></summary>

不需要。这个 skill 只有一份说明和一个没有依赖的 Python 脚本，通过 HTTP 与你的服务器通信。
</details>

<details>
<summary><b>Batonlane 需要语言模型或 API key 吗？</b></summary>

不需要。大家用的是自己的 agent，创建工作流时也有内置的问题。接入模型后，访谈会更灵活。无人值守的 worker 如果要启动 agent，
那个 agent 需要能访问模型。
</details>

<details>
<summary><b>Batonlane 会读取我的对话吗？</b></summary>

你和 agent 的对话不会上传。Batonlane 保存的是 agent 写进 ticket 的内容和附上的文件。
</details>

## 配置

| 变量 | 用途 |
|---|---|
| `BATONLANE_DATABASE_URL`、`BATONLANE_ADMIN_TOKEN` | 必填。admin token 只用来签发其他 token |
| `BATONLANE_PUBLIC_URL` | 写进安装脚本和链接的网址，请使用域名 |
| `BATONLANE_WEBHOOK_URL`、`BATONLANE_REMIND_HOURS` | 需要人处理时 POST 的地址；几小时后第一次提醒，默认 24 |
| `BATONLANE_LDAP_*`、`BATONLANE_LLM_*`、`BATONLANE_CATALOG_*` | 登录、语言模型和 skill，见[创建工作流](docs/en/builder.md) |
| `BATONLANE_TICK_SECONDS`、`BATONLANE_DB_POOL` | 默认 5 和 10 |
| `BATONLANE_URL`、`BATONLANE_TOKEN`、`BATONLANE_AGENT`、`BATONLANE_CAPABILITIES`、`BATONLANE_TICKET_TIMEOUT`、`BATONLANE_LEASE_SECONDS` | 供 runner 使用 |

## 开发

| 文件夹 | 内容 |
|---|---|
| `server/` | HTTP API、调度器、网页。Python 3.12 以上、FastAPI、PostgreSQL 15 以上 |
| `skill/batonlane-tickets/` | skill 和它的命令行客户端，只用 Python 标准库 |
| `runner/` | 无人值守的 worker |
| `deploy/` | Dockerfile 和 Kubernetes manifest |

```sh
uv sync && uv run playwright install chromium
docker run -d --name batonlane-test-db -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1:5433:5432 postgres:17
BATONLANE_TEST_DSN=postgresql://postgres@localhost:5433/postgres uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

测试会自己创建并删除数据库，不需要语言模型。装了 OpenLDAP 的 `slapd` 会一并测试登录，没装就跳过。
`BATONLANE_TEST_CHROMIUM` 可以指定已有的 Chromium。修改 [`service.py`](server/batonlane_server/service.py) 之前，请先阅读文件开头的说明，
调度器是否正确取决于那些锁定规则。

欢迎通过 [issue](https://github.com/tarotw/batonlane/issues) 或 pull request 报告问题、提问或修正翻译。

## 许可证

[Apache License 2.0](LICENSE)
