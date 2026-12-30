<div align="center">

<img src="docs/images/logo.svg" width="72" alt="Batonlane logo">

# Batonlane

**給 Claude Code、Codex、OpenCode 共用的 ticket 佇列與工作流交接 server，可自行架設**

[![License: Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-1b4b9b)](LICENSE)
![Status: early](https://img.shields.io/badge/status-early-orange)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-1b4b9b)
![PostgreSQL 15+](https://img.shields.io/badge/PostgreSQL-15+-1b4b9b)

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

[快速開始](#快速開始) · [運作方式](#運作方式) · [文件](#文件) · [目前狀態](#目前狀態)

</div>

Batonlane 讓人和 AI coding agent 一起完成耗時的工作。一個人在 Claude Code 開始，同事用 Codex 接著做，第三個人在瀏覽器審核，
費時的步驟晚上交給無人值守的 worker。每個人只要安裝同一個 [agent skill](skill/batonlane-tickets/SKILL.md)，不需要設定 MCP server
或 plugin。

工作的狀態放在你的 server，不放在任何一段對話裡。任何 session 都可以丟掉：下一個人用自己習慣的工具領 ticket，
就看得到之前決定了什麼、產出了哪些檔案。

<a href="docs/video/batonlane-zh-TW.mp4"><img src="docs/images/video-zh-TW.png" width="640" alt="觀看介紹影片：90 秒，有字幕"></a>

[觀看介紹影片：90 秒，有字幕](docs/video/batonlane-zh-TW.mp4)。也有[英文版](docs/video/batonlane-en.mp4)。

![建立工作流的頁面：流程圖上每個人一條泳道，旁邊是訪談](docs/images/builder-zh-TW.png)

## 為什麼需要 Batonlane

| 團隊使用 coding agent 時的問題 | Batonlane 的做法 |
|---|---|
| 來龍去脈留在某個人的對話裡 | 每一步結束時都留下交接：摘要、決定、下一步、風險和檔案 |
| 每個人習慣的工具不同 | Claude Code、Codex、OpenCode 從同一個佇列領 ticket |
| 說不清楚是誰核准了什麼 | 有核准關卡、指定審核人，以及無法改寫的歷史紀錄 |
| 各團隊寫的 skill，別人找不到 | 集中在一份目錄，直接讀取你們的 git repo |
| 做事的流程只存在腦中 | 用訪談整理成任何人都能啟動的工作流 |

**適合：** 工作要經過好幾個人、花上幾小時或幾天，例如測試循環、版本發布、問題調查。**不適合：** 一個人在一個 session
裡就能做完的事，用 agent 自己的待辦清單就夠了。

## 功能

- **共用的 ticket 佇列。** 支援相依、優先順序、重試、排程，以及共用設備的數量限制。
- **人和 agent 之間的交接。** 可以把步驟交給同事、延後兩小時，或附上理由退回先前的步驟。
- **決定權在人。** 在瀏覽器核准、審核、回答問題。使用者連接的 agent 永遠不能核准。
- **工作流建立介面。** 網頁會問你怎麼做事、替步驟找到對應的 skill，並指出還缺什麼。可以接任何 OpenAI 相容的語言模型，
  沒有模型時就用內建的問題。
- **在網頁上執行步驟。** 沒有自己的 agent，也能和內建的 agent 一起完成步驟。它透過你允許的 MCP server 工作，每次更動前都會先問你。需要語言模型。
- **Skill 目錄。** 收集各團隊的 `SKILL.md` 資料夾，有人的版本過期時會提醒。
- **無人值守的 worker。** runner 在容器裡領 ticket，啟動 agent 或你自己的程式。
- **在自己的網路裡執行。** 一個無狀態的 server 加上 PostgreSQL，可用 Docker 或 Kubernetes 部署，以 LDAP 或 Active Directory
  登入。介面有繁體中文和英文。

## 運作方式

```mermaid
flowchart LR
  subgraph tools["每個人自己的工具"]
    CC["Claude Code"]
    CX["Codex"]
    OC["OpenCode"]
  end
  RUN["Runner<br/>無人值守"]
  WEB["瀏覽器<br/>建立、核准、回答"]
  subgraph server["你的 server"]
    API["Batonlane<br/>佇列、排程器、網頁"]
    DB[("PostgreSQL")]
  end
  CC -->|skill| API
  CX -->|skill| API
  OC -->|skill| API
  RUN --> API
  WEB --> API
  API --- DB
```

1. **建立**工作流：在瀏覽器裡完成，或直接寫 [YAML](examples/workflows/regression.yaml)。
2. **啟動**：Batonlane 會建立一個 case，每個步驟各有一張 ticket。
3. **執行**：問你的 agent「接下來做什麼？」。它會領 ticket、完成工作、附上檔案並寫好交接。
4. **決定**：有關卡的步驟，由人核准或退回。新的工作流也一樣，要有人審核過，其他人才能用。
5. **接續**：下一步交到下一個人手上，用他自己的工具，需要知道的都在裡面。

![「審核」頁面：同事交出來的結果和報告，可以通過或退回](docs/images/review-zh-TW.png)

### 名詞

| 名詞 | 意思 |
|---|---|
| **case** | 一件完整的工作，例如「驗證 build 12」 |
| **ticket** | case 裡的一個步驟，一次由一個 worker 持有 |
| **lease** | 對 ticket 的限時持有權。worker 消失就會失去它，遲到的 worker 寫不進來 |
| **handoff** | 完成時留下的交接：`summary`、`decisions`、`next`、`risks` |
| **workflow** | 產生 ticket 的 YAML 範本，有版本 |
| **gate** | 步驟開始前要人核准，或完成後要人審核 |
| **resource** | 限量的共用設備 |

已完成的 ticket 不會重開。`rework` 會複製出需要重做的步驟，所以歷史不會被改寫。

## 快速開始

需要 Docker 和 Compose。以下會用虛構的人員和 skill 啟動 Batonlane，不需要語言模型：

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

打開 `http://localhost:8080`，用 `alice` / `alice-demo` 登入，選「工作流 → 建立工作流」。

**連接你的 agent。** 需要 Python 3.9 以上：

```sh
curl -fsSL http://localhost:8080/install.py | python3 -
python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py login --url http://localhost:8080
```

在瀏覽器確認代碼，然後問 agent「接下來做什麼？」。Codex 預設擋網路，也連不到 `localhost`，請看
[Codex 的設定](docs/zh-TW/agents.md#codex)。

**第一次接觸 Batonlane？** [第一次使用](docs/zh-TW/quickstart.md)用大約十分鐘，帶你把一件工作從 Alice 交給 Bob 再交回來。
接著可以試試[範例](examples/README.zh-TW.md)。

**正式使用時，** 請替 server 準備 DNS 名稱和 HTTPS，並接上公司的帳號目錄。從[安裝 server](docs/zh-TW/install.md) 開始。

## 文件

| 文件 | 內容 |
|---|---|
| [第一次使用](docs/zh-TW/quickstart.md) | 在自己的電腦上花十分鐘走一遍，不需要語言模型 |
| [範例](examples/README.zh-TW.md) | 可以直接複製的小工作流：退回、核准、同時進行、用程式當 worker |
| [安裝 server](docs/zh-TW/install.md) | Docker、Kubernetes、token、排程、通知、備份、升級 |
| [從 OpenCode 執行工作流](docs/zh-TW/opencode.md) | 給使用者：設定、從頭到尾走一次、可以怎麼說、遇到問題 |
| [接上 agent](docs/zh-TW/agents.md) | 安裝 skill、agent 之間怎麼交接、無人值守的 worker |
| [建立工作流](docs/zh-TW/builder.md) | 訪談、LDAP 登入、skill 目錄、接上語言模型 |
| [在網頁上執行步驟](docs/zh-TW/web-steps.md) | 連接其他系統、身分、確認 |
| [技術文件](docs/zh-TW/technical.md) | 架構、狀態、排程規則、HTTP API、資料庫、安全 |
| [移入公司內部](docs/zh-TW/handover.md) | 帶進封閉網路、接上 GPT-6.2 Sol 和 OpenCode、三段評估與結果表 |
| [訪談 AI harness](docs/zh-TW/harness.md) | 訪談的 agent 怎麼做的、Pydantic AI 入門、怎麼改成符合公司流程、多人同時使用 |
| [驗證紀錄](docs/zh-TW/acceptance.md) | 測試結果，以及還沒有人試過的部分 |

## 目前狀態

Batonlane 還是早期版本，細節見[驗證紀錄](docs/zh-TW/acceptance.md)。

| 已經驗證 | 還沒試過 |
|---|---|
| 真正的 Claude Code、Codex、OpenCode 完成一次接力，由一個人操作 | 多人團隊實際使用 |
| 所有需要人操作的步驟，以瀏覽器自動測試 | 專案以外的人使用 |
| 用 OpenLDAP 和 Samba 的 Active Directory 登入 | 微軟自己的 Active Directory |
| 用內建問題和假模型進行訪談 | 用真正的語言模型訪談 |
| runner 執行程式 | runner 搭配真正的模型 |
| Kubernetes manifest 通過檢查 | 真正的叢集、Windows、macOS |

快速開始已經用 Docker 從頭到尾跑過，但當時連不到 Debian 的套件伺服器，所以 server 和試用帳號目錄用了別的 base image。
如果在你那邊失敗，請[開 issue](https://github.com/tarotw/batonlane/issues) 告訴我們。

## 安全上的限制

- **關卡約束的是流程，不是能力。** 持有 `work` token 的人可以自己建立沒有關卡的 case。真正危險的操作，
  要在執行它的系統上控管。
- **runner 會把 token 交給它啟動的 agent，** 並關掉 agent 的確認提示。只能在容器裡執行，使用專屬的 token，並限定 project。
- **`/metrics`、`/install.py`、`/skill.tar.gz` 不需登入。** server 要放在內網，或在 ingress 擋住這些路徑。
- `lab` 這類 capability 只用來分派工作，不是權限。

## 常見問題

<details>
<summary><b>哪些 coding agent 可以使用 Batonlane？</b></summary>

已經測試過 Claude Code、Codex 和 OpenCode。其他能讀 `SKILL.md` 又能執行指令的工具應該也可以，除此之外都能直接使用
[HTTP API](docs/zh-TW/technical.md#http-api)。
</details>

<details>
<summary><b>需要 MCP server 嗎？</b></summary>

不需要。這個 skill 只有一份說明和一支沒有相依套件的 Python 程式，透過 HTTP 和你的 server 溝通。
</details>

<details>
<summary><b>Batonlane 需要語言模型或 API key 嗎？</b></summary>

用自己的 agent 就不需要，建立工作流時也有內建的問題。接上模型，訪談會更有彈性；[在網頁上執行步驟](docs/zh-TW/web-steps.md)則一定要有模型。無人值守的 worker 如果要啟動 agent，
那個 agent 需要能連到模型。
</details>

<details>
<summary><b>Batonlane 會讀取我的對話嗎？</b></summary>

你和 agent 的對話不會上傳。Batonlane 儲存的是 agent 寫進 ticket 的內容和附上的檔案。
</details>

## 設定

| 變數 | 用途 |
|---|---|
| `BATONLANE_DATABASE_URL`、`BATONLANE_ADMIN_TOKEN` | 必填。admin token 只用來發放其他 token |
| `BATONLANE_PUBLIC_URL` | 寫進安裝程式和連結的網址，請用 DNS 名稱 |
| `BATONLANE_WEBHOOK_URL`、`BATONLANE_REMIND_HOURS` | 需要人處理時 POST 的位址；幾小時後第一次提醒，預設 24 |
| `BATONLANE_LDAP_*`、`BATONLANE_LLM_*`、`BATONLANE_CATALOG_*` | 登入、語言模型和 skill，見[建立工作流](docs/zh-TW/builder.md) |
| `BATONLANE_TICK_SECONDS`、`BATONLANE_DB_POOL` | 預設 5 和 10 |
| `BATONLANE_URL`、`BATONLANE_TOKEN`、`BATONLANE_AGENT`、`BATONLANE_CAPABILITIES`、`BATONLANE_TICKET_TIMEOUT`、`BATONLANE_LEASE_SECONDS` | runner 使用 |

## 開發

| 資料夾 | 內容 |
|---|---|
| `server/` | HTTP API、排程器、網頁。Python 3.12 以上、FastAPI、PostgreSQL 15 以上 |
| `skill/batonlane-tickets/` | skill 和它的指令程式，只用 Python 標準函式庫 |
| `runner/` | 無人值守的 worker |
| `deploy/` | Dockerfile 和 Kubernetes manifest |

```sh
uv sync && uv run playwright install chromium
docker run -d --name batonlane-test-db -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1:5433:5432 postgres:17
BATONLANE_TEST_DSN=postgresql://postgres@localhost:5433/postgres uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

測試會自己建立並刪除資料庫，不需要語言模型。裝了 OpenLDAP 的 `slapd` 會一併測試登入，沒裝就跳過。
`BATONLANE_TEST_CHROMIUM` 可以指定已經有的 Chromium。修改 [`service.py`](server/batonlane_server/service.py) 之前，請先讀檔案開頭的說明，
排程器是否正確取決於那些鎖定規則。

歡迎用 [issue](https://github.com/tarotw/batonlane/issues) 或 pull request 回報問題、提問或修正翻譯。

## 授權

[Apache License 2.0](LICENSE)
