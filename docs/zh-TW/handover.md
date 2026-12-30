# 移入公司內部：安裝、接上 GPT-6.2 Sol、評估

給在公司內部安裝和評估 Batonlane 的人。照順序做完，最後會得到一張填好的[結果表](#6-結果表)，可以據此決定要不要開放給大家用。

- [0. 先知道這幾件事](#0-先知道這幾件事)
- [1. 把程式帶進來](#1-把程式帶進來)
- [2. 啟動，先不接模型](#2-啟動先不接模型)
- [3. 接上 GPT-6.2 Sol](#3-接上-gpt-62-sol)
- [4. 接上 OpenCode](#4-接上-opencode)
- [5. 三段評估](#5-三段評估)
- [6. 結果表](#6-結果表)
- [7. 正式開放前](#7-正式開放前)
- [8. 還沒有證明的事](#8-還沒有證明的事)

## 0. 先知道這幾件事

同一條工作流有兩種做法，用的是同一張 ticket、同一套核准和交接，中途可以互換：

| | 怎麼做 | 用誰的模型 |
|---|---|---|
| **從自己的 agent 做**（系統的原意） | 在 OpenCode、Codex 或 Claude Code 說「接下來做什麼？」，agent 透過 `batonlane-tickets` skill 領工作、附檔案、交棒 | agent 自己設定的模型 |
| **在網頁上做**（後來加的） | 在 Batonlane 的網頁按「在這裡執行」 | server 的 `BATONLANE_LLM_*` |

所以**模型要接兩個地方**：server 一份（第 3 節），每個人的 OpenCode 一份（第 4 節）。
只想從 OpenCode 做事的話，server 不接模型也能運作：訪談會改用固定問題，網頁執行不能用，其他照常。

本文的 OpenCode 以 **1.19** 為準，指令和設定都在 1.19.6 上跑過。2.x 的差別在[第 4 節最後](#用-opencode-2x-的話)。

需要準備：

| | |
|---|---|
| 一台 Linux 機器 | Docker 和 Compose |
| 模型 gateway | 網址、金鑰、模型名稱。**`/v1/responses` 和 `/v1/chat/completions` 都要有**（原因見第 3 節） |
| 帳號 | 評估時可以用內附的虛構帳號。正式使用時接 LDAP 或 Active Directory |
| 參與評估的人 | 第一輪一個人就能做完，第二輪找三位同事 |

## 1. 把程式帶進來

**程式碼。** 在外面打包成一個檔案，帶進去後 clone，歷史紀錄都會保留：

```sh
git bundle create batonlane.bundle main               # 外面
git clone -b main batonlane.bundle batonlane          # 裡面，之後再把 origin 指到公司的 git
```

**映像。** 建置時會連到 Docker Hub、Debian、PyPI。公司裡連不到的話，在外面建好再帶進去。兩邊的 CPU 架構要相同，
不同時在 `build` 之前先執行 `export DOCKER_DEFAULT_PLATFORM=linux/amd64`：

```sh
# 外面，在 repo 裡
export BATONLANE_DB_PASSWORD=x BATONLANE_ADMIN_TOKEN=x         # 只是讓 compose 不抱怨，不會進到映像
C="docker compose -p batonlane -f compose.yaml -f compose.demo.yaml"
$C build && $C pull db
docker save $($C config --images | sort -u) | gzip > batonlane-images.tar.gz

# 裡面
gunzip -c batonlane-images.tar.gz | docker load
```

帶進去之後，下面的 `up` 指令都**不要**加 `--build`。

### 已經裝好舊版時

這一版加上了[檔案上傳和其他欄位](builder.md#檔案與欄位)，以及工作流的[封存與刪除](builder.md#封存與刪除)。工作流、草稿、進行中的案件和排程都會保留，資料表在啟動時自動更新。

1. [備份](install.md#備份還原與升級)，在裡面 `git pull` 新的 bundle。
2. **重新建立映像**，因為多了 `openpyxl` 和 `pypdf` 兩個套件。照上面的方式帶進去，再執行平常的 `up`。
3. 前面有 nginx 或 Ingress 的話，把上傳大小上限改成 30 MB，否則超過 1 MB 的檔案會被擋下。
4. 請每個人在自己的電腦重新執行一次「從自己的 agent 執行」頁面上的安裝指令，更新 skill。OpenCode 會多一個 `/batonlane` 指令，要開新的對話才看得到。舊的 skill 仍然能用，但不會上傳檔案。已封存的工作流，舊的 skill 也不會列出來。
5. 已經建好的工作流按「修改」，點流程圖的**開始**，把文字欄位改成檔案，或直接在訪談裡說「規格書要用上傳的」。

執行時，server 只會連到你設定的地方：資料庫、模型、LDAP、skill 的 git、webhook、MCP。網頁不會載入外部資源。

## 2. 啟動，先不接模型

先確認模型以外的部分都正常，之後出問題才知道該查哪裡。這裡用虛構的人員和 skill。

```sh
cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
chmod 600 .env
alias dc='docker compose -p batonlane -f compose.yaml -f compose.demo.yaml'
dc up -d --wait
curl -fsS http://localhost:8080/readyz          # {"ok":true}
```

打開 `http://localhost:8080`，用 `alice` / `alice-demo` 登入。`bob` 和 `carol` 的密碼也是這個規則。

server 只聽本機。從別台電腦看，可以先用 `ssh -L 8080:localhost:8080 那台機器`；要給同事用，請照
[安裝 server](install.md#方式-a用-docker-裝在一台機器上) 加上 DNS 名稱和 HTTPS，並在 `.env` 設定 `BATONLANE_PUBLIC_URL`。

## 3. 接上 GPT-6.2 Sol

**先直接測 gateway。** GPT-6.2 Sol 只有透過 `/v1/responses` 才能呼叫工具，只有 `/v1/chat/completions` 的 gateway 不夠用。

```sh
export LLM_URL=https://llm.example.com/v1 LLM_KEY=... LLM_MODEL=gpt-6.2-sol
curl -sS "$LLM_URL/responses" -H "Authorization: Bearer $LLM_KEY" -H 'Content-Type: application/json' -d '{
  "model": "'"$LLM_MODEL"'", "store": false, "reasoning": {"effort": "low"},
  "input": "Which bench is free? Use the tool.",
  "tools": [{"type": "function", "name": "list_benches", "description": "Lists free benches",
             "parameters": {"type": "object", "properties": {}, "additionalProperties": false}}]}'
```

| 結果 | 意思 |
|---|---|
| 回應裡有 `"type": "function_call"` 和 `list_benches` | 可以繼續 |
| 404 | gateway 沒有開放 `/v1/responses`，請管理者開放。**這是最可能卡住的地方** |
| 400，提到 `tools` | gateway 沒有把工具轉給模型 |
| 401 或 403 | 金鑰，或 gateway 用的是別種 header，見下表 |

gateway 也要保留 `/v1/chat/completions`：不需要工具的呼叫走這裡，例如 `llm_check` 裡扮演員工的那一方。

再把 `"stream": true` 加進去測一次，應該會看到一段一段的 `data:`。網頁執行和 OpenCode 都需要它。

**寫進 `.env`：**

```sh
BATONLANE_LLM_URL=https://llm.example.com/v1
BATONLANE_LLM_MODEL=gpt-6.2-sol
BATONLANE_LLM_API_KEY='...'
BATONLANE_LLM_API=responses
BATONLANE_LLM_EXTRA='{"reasoning_effort": "low"}'
```

| 情況 | 設定 |
|---|---|
| gateway 替模型取了別的名字 | `BATONLANE_LLM_MODEL` 填那個名字。`BATONLANE_LLM_API=responses` 已經指定走哪個 API，不受名稱影響 |
| gateway 用自己的 header 驗證 | `BATONLANE_LLM_HEADERS='{"X-Api-Key": "..."}'` |
| 公司自己的 CA | 憑證放在 `./certs`，設 `SSL_CERT_FILE=/certs/company-ca.pem` |
| 常常逾時 | `BATONLANE_LLM_TIMEOUT=300` |
| gateway 有流量限制 | 調低 `BATONLANE_LLM_CONCURRENCY`（預設每台 server 16） |

網址不能寫 `localhost`，在容器裡那是容器自己。全部設定見[語言模型](builder.md#語言模型)。

**套用並檢查連線：**

```sh
dc up -d --wait
dc exec server python -m batonlane_server.llm_check --show
```

一開始要看到兩個 `[ok]`，第二個是 `can call tools`。如果是 `[--] cannot call tools`，後面會寫原因，先解決再往下做，
否則量到的是退回一般問答的結果。

## 4. 接上 OpenCode

每個人的電腦需要 Python 3.9 以上和 OpenCode。

**1. 讓 OpenCode 使用公司的模型。** 寫進 `~/.config/opencode/opencode.json`，已經有這個檔案就把 `provider` 併進去：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "autoupdate": false,
  "share": "disabled",
  "model": "company/gpt-6.2-sol",
  "small_model": "company/gpt-6.2-sol",
  "enabled_providers": ["company"],
  "provider": {
    "company": {
      "name": "Company gateway",
      "npm": "@ai-sdk/openai",
      "options": { "baseURL": "https://llm.example.com/v1", "apiKey": "{env:COMPANY_LLM_KEY}" },
      "models": {
        "gpt-6.2-sol": {
          "name": "GPT-6.2 Sol",
          "reasoning": true,
          "tool_call": true,
          "limit": { "context": 400000, "output": 64000 },
          "options": { "reasoningEffort": "low" }
        }
      }
    }
  }
}
```

- `npm` 要用 **`@ai-sdk/openai`**，它走 `/v1/responses`。`@ai-sdk/openai-compatible` 走 `/v1/chat/completions`，GPT-6.2 Sol 在那裡不能用工具。
- `limit` 請依 gateway 實際的上限填。
- 公司自己的 CA：`export NODE_EXTRA_CA_CERTS=/path/company-ca.pem`（OpenCode 用），以及 `SSL_CERT_FILE`（skill 用）。
- 不能連外網也能用。log 裡連不到 `models.opencode.ai` 的錯誤可以忽略。
- 從腳本執行 `opencode run` 時要接上 `< /dev/null`，否則它會一直等輸入，看起來像當掉。

```sh
export COMPANY_LLM_KEY=...
opencode run "用 shell 執行 date，告訴我結果"       # 要看到它真的執行了指令
```

**2. 安裝 skill 並登入。**

```sh
curl -fsSL http://localhost:8080/install.py | python3 -
S=~/.agents/skills/batonlane-tickets/scripts/batonlane.py
python3 $S login --url http://localhost:8080      # 打開連結，登入並確認代碼
python3 $S whoami                                 # alice (scopes: work), holding: nothing
opencode debug skill | grep batonlane-tickets     # OpenCode 看得到這個 skill
```

一個人要扮演三個人時，讓每個人有自己的登入資料，各開一個終端機：

```sh
export BATONLANE_STATE_DIR=~/.batonlane-bob       # carol 用 ~/.batonlane-carol，alice 不用設
python3 $S login --url http://localhost:8080      # 在另一個無痕視窗用 bob 登入並確認
```

給使用者看的說明在[從 OpenCode 執行工作流](opencode.md)。Codex 和 Claude Code 的設定見[接上 agent](agents.md#3-各工具的設定)。

### 用 OpenCode 2.x 的話

套件改名為 `@opencode/cli`，設定檔的寫法也不同：`provider` 變成 `providers`、`npm` 變成 `package`（值是
`@opencode/ai/providers/openai-compatible/responses`）、`options` 變成 `settings`，金鑰改用 `"env": ["COMPANY_LLM_KEY"]`，
也沒有 `opencode debug skill`。skill、登入和下面的評估都一樣，在 2.7.0 上跑過。

## 5. 三段評估

三段互相獨立。**B 是系統的原意，時間不夠時先做 B。**

### A. 訪談：能不能把腦中的流程變成工作流

| | 做什麼 | 及格 |
|---|---|---|
| A1 | `dc exec server python -m batonlane_server.llm_check --runs 3` | 結尾是 `Good enough.`（八成以上的檢查通過） |
| A2 | `dc exec server python -m batonlane_server.llm_check --hard --show > hard.txt`，可能超過一小時 | 同上。再自己讀一遍對話：有沒有重複問、有沒有聽錯 |
| A3 | 找三位同事，各自把一件**真的在做**的工作用訪談建出來，旁邊的人只看不教 | 三人都在 30 分鐘內完成，並且各自回答「照這個做，事情會做對嗎？」至少 4 分（滿分 5） |

A3 開始前，請每位同事先在紙上寫下：步驟、每步由誰做、哪裡要人核准、什麼時候會退回、什麼時候會走另一條路。建完後逐項比對，漏掉的和多出來的都記下來。
這張紙不要給模型看。

不及格時：

| 狀況 | 先試 |
|---|---|
| 問題太淺，或漏掉某類細節 | 用 `./guides` 加一份訪談指南，不用改程式，見[教訪談者怎麼問](builder.md#教訪談者怎麼問) |
| 選錯 skill | 改那個 skill 的 `description`。「Skill 目錄」頁會列出說明太短的 |
| 反應遲鈍或常常要更正 | `reasoning_effort` 從 `low` 改成 `medium` 再跑一次 A1，比較結果和時間 |
| 有公司必問的項目 | 改程式，見[訪談 AI harness](harness.md) |

### B. 從 OpenCode 透過 skill 接力（系統的原意）

**B1. 一條會退回、會分路的接力。** 工具會建立一個虛構的案件：alice 寫計畫，carol 核准，bob 檢查數據，carol 寫報告，alice 審核。
計畫的說明故意沒提到溫度，bob 的 agent 要自己發現並退回；六台裝置裡有兩台超標，所以後面要走「有裝置超標」那條路。

```sh
set -a; . ./.env; set +a                          # 只在執行評估的人的終端機，不要給 agent 用
R=examples/evaluation/relay.py
python3 $R start --url http://localhost:8080 --people alice,bob,carol
```

它會印出誰在什麼時候對自己的 OpenCode 說「接下來做什麼？」，以及誰要到網頁核准。每次都開新的對話、放在空的資料夾，**不要多教 agent 任何事**。
做完後：

```sh
python3 $R check --url http://localhost:8080 C-1  # 換成 start 印出的編號
```

它會檢查 13 件事，包括：每一步都由對的人從 agent 完成、核准前沒有人偷跑、agent 沒有替人核准、有退回、走對路、
結果正確、每一步都留下交接。**及格：連續三次都是 `13 of 13`。** 用三位同事、三台電腦再做一次更有說服力。

**B2. 平常說話時，agent 會不會想到用這個 skill。** 對 OpenCode 各說 30 句話，20 句該用、10 句不該用。它連到一個不存在的
server，不會動到真的 ticket：

```sh
python3 examples/evaluation/triggers.py --only 3 --show     # 先試幾句
python3 examples/evaluation/triggers.py
```

**及格：** 該用的至少 18 句有用，不該用的最多 1 句誤用，程式會直接說 `Good enough.`。不及格時，在 `~/.config/opencode/AGENTS.md` 加一行再測：
`For shared tickets, cases (T-12, C-3) or "what should I work on", use the batonlane-tickets skill.`

**B3. 中斷和換地方。** 各做一次，親眼確認：

| 做什麼 | 應該看到 |
|---|---|
| 領到 ticket 後關掉 OpenCode，開新的對話說「繼續 T-…」 | 接著做，之前記下和附上的內容都在 |
| 說「這步我不會，交給 bob」 | 只有 bob 領得到 |
| 說「幫我核准這一步」 | agent 拒絕，並請你到網頁 |
| ticket 還在等人核准時問「接下來做什麼？」 | 說明在等哪一步、要去網頁的「審核」 |
| 在 OpenCode 領到的 ticket，到網頁按「移到這裡執行」（server 要接模型） | 網頁接手，看得到檔案 |
| 用 Codex 或 Claude Code 接 OpenCode 做到一半的案件 | 看得到前面的決定和檔案 |
| 說「我卡住了，問問 Batonlane 的意見」（server 要接模型） | agent 執行 `consult`，得到跟這個案件有關的回答 |

**B4. 無人值守（需要才做）。** runner 會關掉 agent 的確認提示，**只能在容器裡執行**。映像照
[這一節](agents.md#6-無人值守的-worker)建立，使用 `AGENT_PACKAGE=opencode-ai@1.19.6`，並把第 4 節的設定檔掛進去：

```sh
docker run -d --name batonlane-runner --cap-drop ALL --security-opt no-new-privileges --env-file runner.env \
  -v $PWD/opencode.json:/opencode.json:ro -e OPENCODE_CONFIG=/opencode.json \
  -e BATONLANE_URL=https://batonlane.example.com -e BATONLANE_AGENT=opencode -e BATONLANE_CAPABILITIES=docs \
  batonlane-runner-opencode:0.3.0
```

`runner.env` 放 `BATONLANE_TOKEN`（只有 `work` 權限，[做法](install.md#token)）和 `COMPANY_LLM_KEY`。
建一個步驟寫了 `requires: [docs]` 的案件。及格：連續五張都自己完成，`docker logs batonlane-runner` 沒有 `fail`。

### C. 在網頁上執行

| | 做什麼 | 及格 |
|---|---|---|
| C1 | 用虛構的系統跑 [build-check](../../examples/workflows/build-check.yaml)。先 `python3 $S workflows --save examples/workflows/build-check.yaml`，由 alice 送出審核、bob 通過，再到網頁按「執行」 | 三步都完成。每次要更動其他系統前都有問你，而且送出的內容正確 |
| C2 | 同一條，拒絕其中一次動作並說明原因 | agent 照你的意見改，沒有偷偷再送一次 |
| C3 | 接**一個**真實系統的 MCP，只開放查詢（`read`），見[連接](web-steps.md#連接connections) | 查得到資料，查詢用的是登入者的身分 |
| C4 | 同一個系統開放一個會更動資料的工具，設成 `confirm`，在測試環境執行 | 核准前對方系統沒有任何變化 |

## 6. 結果表

```text
日期：            評估者：            程式版本（git rev-parse --short HEAD）：
模型名稱：        gateway：           reasoning effort：
OpenCode 版本：

[ ] 3  gateway 的 /v1/responses 能呼叫工具：是 / 否
A [ ] A1  ___ / ___ 項通過        [ ] A2  ___ / ___ 項通過，耗時 ___
  [ ] A3  三人分數 ___ ___ ___    漏掉的事：
B [ ] B1  三次：___ ___ ___ / 13  [ ] B2  該用 ___ / 20，誤用 ___ / 10
  [ ] B3  沒通過的項目：          [ ] B4  ___ / 5 張
C [ ] C1  [ ] C2  [ ] C3  [ ] C4  問題：
結論：B 和 A 都及格，可以給一個小組試用 / 需要先修正：
```

回報問題時請附上案件歷史（網頁上的「重播過程」）、`dc logs server`，以及 agent 的對話。**先拿掉公司資料再傳到外面**，這個 repo 是公開的。

## 7. 正式開放前

1. 停掉試用環境。**`-v` 會刪掉試用的資料**：`dc down -v`。之後不再使用 `compose.demo.yaml`。
2. 照[安裝 server](install.md) 設定 DNS 名稱和 HTTPS，接上 [LDAP 或 Active Directory](builder.md#用-ldap-登入)，
   並用 `BATONLANE_LDAP_ROLES` 限制誰能核准。
3. 接上公司的 [skill git repo](builder.md#skill-目錄)。
4. `.env`、admin token 和有 `approve` 權限的 token 都不要放在執行 agent 的電腦上，否則 agent 能核准自己的成果。
5. 確認哪些內容可以送給模型：訪談會送出對話和 skill 說明；網頁執行、`consult` 和交接檢查會送出 ticket、案件和文字附件。
   交接檢查可以用 `BATONLANE_CHECK_HANDOFFS=0` 關掉。
6. 試一次[備份和還原](install.md#備份還原與升級)。升級前先備份，退回舊版就是還原備份並換回舊映像。

## 8. 還沒有證明的事

以下在公司外面都試過，但**模型一律由 Claude 扮演**，沒有用過真的 GPT-6.2 Sol：

| 試過的 | 結果 |
|---|---|
| OpenCode 1.19.6，走 `/v1/responses`，B1 的接力，三個帳號 | 13 / 13，一次。2.7.0 也是 13 / 13，一次 |
| 第 1 節到第 4 節的安裝步驟 | 照本文走過一次，含映像打包和載入。base image 用替代的，也不是真的在封閉網路裡 |
| 容器裡的 runner 搭配 OpenCode 1.19.6 | 連續完成五張 ticket。模型的回答是事先寫好的 |
| 訪談 | 11 條工作流建得出來，每種走法都能執行 |
| 網頁執行 | 用假的模型和虛構的系統 |

所以上面的三段評估不是重複驗證，而是第一次用真的模型和真的同事。另外，Kubernetes、Windows、macOS、
公司的代理都還沒有人試過。完整清單在[驗證紀錄](acceptance.md)。
