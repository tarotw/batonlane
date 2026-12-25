# 接上 agent，以及它們怎麼合作

[English](../en/agents.md) · 前一步：[安裝 server](install.md)

Claude Code、Codex、OpenCode 用的是同一個 skill：`batonworks-tickets`。裡面是給 agent 看的說明，加上一支跟 server 溝通的
Python 程式。除此之外不用裝任何東西，不需要 MCP server、外掛或套件。

- [1. 安裝 skill](#1-安裝-skill)
- [2. 登入](#2-登入)
- [3. 各工具的設定](#3-各工具的設定)
- [4. 確認裝好了](#4-確認裝好了)
- [5. agent 之間怎麼溝通](#5-agent-之間怎麼溝通)
- [6. 無人值守的 worker](#6-無人值守的-worker)
- [7. 其他 agent 與既有服務](#7-其他-agent-與既有服務)
- [遇到問題](#遇到問題)

## 1. 安裝 skill

每個人在自己的電腦跑一次，server 升級後再跑一次：

```sh
curl -fsSL https://batonworks.example.com/install.py | python3 -
```

Windows 請下載 `https://batonworks.example.com/install.py`，再執行 `python install.py`。Windows 和 macOS 都還沒有測過。

| 工具 | 從哪裡讀 skill | 安裝程式做什麼 |
|---|---|---|
| Codex | `~/.agents/skills/batonworks-tickets` | 把檔案放在這裡 |
| OpenCode | 同一個資料夾，也會讀 `~/.claude/skills` | 不用另外處理 |
| Claude Code | `~/.claude/skills/batonworks-tickets` | 連結到上面的資料夾；不能建立連結時改用複製 |

**只裝在某個專案：** 把 `BATONWORKS_INSTALL_HOME` 設成專案資料夾，檔案就會放進該專案的 `.agents/skills` 和 `.claude/skills`，
三個工具一樣讀得到。

```sh
curl -fsSL https://batonworks.example.com/install.py | BATONWORKS_INSTALL_HOME=$PWD python3 -
```

skill 由你們自己的 server 發送，所以每個人拿到的都是跟 server 相符的版本。

## 2. 登入

自己執行，或請 agent 執行都可以：

```sh
python3 ~/.agents/skills/batonworks-tickets/scripts/batonworks.py login --url https://batonworks.example.com --can python,docs
```

它會顯示一個連結和一組代碼。打開連結、用公司帳號登入、核對代碼後確認。過程中不會出現 token，所以不會有機密進到對話裡。
`--can` 是這台電腦會做的事，可以省略。步驟寫了 `requires: [lab]` 時，
只有宣告 `lab` 的 worker 會從 `next` 領到。

登入資料存在 `~/.batonworks/config.json`，只有你自己讀得到，三個工具共用。有效期 90 天，
網頁上的「我的 agent」會列出你的連線，也可以中斷。

如果 server 沒有接公司帳號，指令會改問 token。這時請在自己的終端機執行，不要叫 agent 代勞，並使用只有 `work` scope 的 token。

## 3. 各工具的設定

### Claude Code

不設定也能用，但每次執行指令都會問你。要放行這一支程式，把安裝程式印出來的規則加進 `~/.claude/settings.json`。
內容像這樣，家目錄換成你自己的：

```json
{"permissions": {"allow": [
  "Bash(python3 ~/.claude/skills/batonworks-tickets/scripts/batonworks.py *)",
  "Bash(python3 /home/alice/.claude/skills/batonworks-tickets/scripts/batonworks.py *)"
]}}
```

規則是逐字比對的，所以路徑的兩種寫法都要列。

### Codex

Codex 預設擋網路，skill 會連不到 server。在 `~/.codex/config.toml` 只放行這一台：

```toml
default_permissions = "batonworks"

[features]
network_proxy = true

[permissions.batonworks.filesystem]
":root" = "read"
"~/.batonworks" = "write"

[permissions.batonworks.filesystem.":workspace_roots"]
"." = "write"

[permissions.batonworks.network]
enabled = true
allow_local_binding = true   # 名稱解析到內網位址時需要

[permissions.batonworks.network.domains]
"batonworks.example.com" = "allow"
```

- 如果有 `sandbox_mode` 要刪掉，它會蓋過這裡的設定。
- 要用 DNS 名稱。`localhost` 和內網 IP 會繞過 sandbox 的代理，所以仍然被擋。
- 其他網站，以及專案以外的寫入，仍然會被擋。這點用 0.180.0 驗證過。

Codex 只讓模型看到 skill 的**名稱**，看不到描述。我們測試時它每次都選對。如果你的不會，在 `~/.codex/AGENTS.md` 加一行：

```
For shared tickets, cases (T-12, C-3) or "what should I work on", use the batonworks-tickets skill.
```

### OpenCode

不用設定，預設權限就會直接執行。如果你把 `permission.bash` 設成 `ask`，它每次都會問。

## 4. 確認裝好了

```sh
python3 ~/.agents/skills/batonworks-tickets/scripts/batonworks.py whoami          # alice (scopes: work), holding: nothing
codex sandbox -- python3 ~/.agents/skills/batonworks-tickets/scripts/batonworks.py whoami   # 在 Codex 的 sandbox 裡，結果要一樣
opencode debug skill                                                  # 清單裡有 batonworks-tickets
```

Claude Code 請輸入 `/`，找找看有沒有 `batonworks-tickets`。然後對任何一個工具說：**「接下來做什麼？」**

## 5. agent 之間怎麼溝通

agent 之間不會直接對話，一切都透過 server 上的 ticket。所以接手的可以是另一個人、另一台電腦、另一種工具，隔好幾天也沒關係。

```mermaid
sequenceDiagram
  participant A as Alice（Claude Code）
  participant S as Batonworks
  participant B as Bob（Codex）
  participant C as Carol（OpenCode）
  A->>S: next
  S-->>A: T-1「寫計畫」
  A->>S: 附上 plan.md，done 並留下 handoff
  B->>S: next
  S-->>B: T-2，連同 Alice 的 handoff 和 plan.md
  B->>S: rework T-1「漏了一項」
  C->>S: next
  S-->>C: T-3：T-1 的新複本，附舊計畫和 Bob 的理由
```

這段接力用三個真實的工具跑過，見[驗證紀錄](acceptance.md)。

### 你說什麼，會發生什麼

照平常的方式跟 agent 說話就好，指令由它執行（`batonworks` 代表 `python3 …/scripts/batonworks.py`）。

| 你說 | agent 執行 | 效果 |
|---|---|---|
| 「接下來做什麼？」 | `batonworks next` | ticket 歸你，別人拿不到 |
| 「我要接手 T-12」 | `batonworks take T-12` | 同上，但指定某一張 |
| 「把這個發現記下來」 | `batonworks note "…"` | 存在 ticket 上，session 斷了也還在 |
| 「附上報告」 | `batonworks attach report.md` | 下一個人可以下載。上限 5 MiB，更大的用 `--uri` 附連結 |
| 「做完了」 | `batonworks done -f handoff.json` | 後面的步驟可以開始，或先由人審查 |
| 「問主管要用哪一版」 | `batonworks ask "…"` | 問題出現在 dashboard，ticket 先停住 |
| 「交給 Bob」 | `batonworks release --to bob "…"` | 只有 Bob 領得到 |
| 「兩小時後再看」 | `batonworks release --after 2h "…"` | 時間到之前沒有人會領到 |
| 「前面的計畫有錯」 | `batonworks rework T-9 "…"` | 從 T-9 到這裡的步驟都複製出來重做 |
| 「壞掉了」 | `batonworks fail "…"` | 隔一段時間再試，最多 3 次 |
| 「我換到筆電了」 | `batonworks take T-12 --takeover` | 把**你自己的** ticket 移過來，舊 session 不能再寫入 |
| 「把我的做法變成 workflow」 | 訪談後執行 `batonworks workflows --save` | 存成草稿，由人啟用 |

全部指令見 [commands.md](../../skill/batonworks-tickets/references/commands.md)。

### 交接（handoff）

好的交接，讓別人不用回頭問你就能繼續。它由 agent 寫，你可以先看過再送出：

```json
{
  "summary": "40 個案例通過 38 個，結果在 results.csv。",
  "decisions": ["跳過顯示測試：相關程式沒有改動"],
  "next": ["先看第 12 和 31 個案例"],
  "risks": ["逾時設定的改動沒有做壓力測試"]
}
```

接手的人除了這份內容，還會看到目標、每一步的狀態、檔案，以及所有問答。這份全貌由 server 組出來，不必靠誰記得寫總結。

### 等人處理

agent 不能核准。遇到關卡時，它會告訴你正在等待，再由人到 dashboard 的「待我處理」決定：核准或拒絕、通過或退回、回答問題、重試。
退回一定要寫意見，接手的人會先看到它。

### 做到一半 session 斷了

除了沒附上或沒記下的內容，其他都還在。持有權從最後一個指令起算保留 4 小時。開新的 session 說「繼續 T-12」就能接著做；
放著不管，時間到了 ticket 會自動回到佇列。

## 6. 無人值守的 worker

`batonworks-runner` 會自己領 ticket、為每張啟動一個 agent、維持持有權，超過時限就停止 agent。

> runner 會**關掉 agent 自己的確認提示**，只能像下面這樣在容器裡執行。

在 repo 裡，每種 agent 各建一個映像：

```sh
docker build -f deploy/docker/runner.Dockerfile --build-arg AGENT_PACKAGE=@anthropic-ai/claude-code -t batonworks-runner-claude:0.3.0 .
docker build -f deploy/docker/runner.Dockerfile --build-arg AGENT_PACKAGE=@openai/codex             -t batonworks-runner-codex:0.3.0 .
docker build -f deploy/docker/runner.Dockerfile --build-arg AGENT_PACKAGE=opencode-ai               -t batonworks-runner-opencode:0.3.0 .
```

啟動。`BATONWORKS_TOKEN` 和模型的金鑰放在 `runner.env`，權限設成 600：

```sh
docker run -d --name batonworks-runner --cap-drop ALL --security-opt no-new-privileges --env-file runner.env \
  -e BATONWORKS_URL=https://batonworks.example.com -e BATONWORKS_AGENT=claude -e BATONWORKS_CAPABILITIES=docs,python \
  batonworks-runner-claude:0.3.0
```

| 變數 | 意思 |
|---|---|
| `BATONWORKS_AGENT` | `claude`、`codex`、`opencode` 或 `command` |
| `BATONWORKS_CAPABILITIES` | 會做什麼，用來對應 `requires` |
| `BATONWORKS_TICKET_TIMEOUT` | 幾秒後停止 agent，預設 3600 |
| `BATONWORKS_LEASE_SECONDS` | runner 當掉後，多久把 ticket 交給別人，預設 120 |

| 發生什麼事 | runner 怎麼做 |
|---|---|
| agent 結束了，但沒有收尾 ticket | 回報失敗，之後重試 |
| 超過時限 | 停止 agent，回報失敗 |
| 收到關閉要求 | 停止 agent，把 ticket 放回去 |
| 被強制砍掉 | 什麼都不做。持有權到期後由 server 收回 |

每個 runner 要用自己的 `work` token，並限定 project，因為它啟動的 agent 讀得到這個 token。

**目前狀態：** 容器和 `command` 模式跑過。`claude`、`codex`、`opencode` 模式**還沒有搭配真實模型試過**。

## 7. 其他 agent 與既有服務

| 你有的 | 怎麼接 |
|---|---|
| 其他讀 `SKILL.md` 的工具 | 把 skill 裝到它會讀的資料夾 |
| 能執行指令的 agent | 在它的指示裡寫明照 `SKILL.md` 做 |
| 不需要模型的腳本或 API | 用 runner，設 `BATONWORKS_AGENT=command` |
| 其他 | 直接用 [HTTP API](technical.md#http-api) |

這種 runner 映像在建立時不用加 `AGENT_PACKAGE`。`command` worker 可以從工作資料夾的 `ticket.json` 讀到 ticket，
收尾用的是同一支程式：

```sh
docker run -d --cap-drop ALL --env-file runner.env -e BATONWORKS_URL=https://batonworks.example.com \
  -e BATONWORKS_AGENT=command -e BATONWORKS_CAPABILITIES=lab -v $PWD/submit.sh:/opt/submit.sh:ro \
  -e BATONWORKS_COMMAND='sh /opt/submit.sh' batonworks-runner:0.3.0
```

```sh
# submit.sh
BATONWORKS=/home/batonworks/.agents/skills/batonworks-tickets/scripts/batonworks.py
if /opt/start-the-job > result.txt; then      # 你自己的程式，跟這支腳本一樣掛進容器
  python3 $BATONWORKS attach result.txt && python3 $BATONWORKS done --summary "工作完成，結果在 result.txt"
else
  python3 $BATONWORKS fail "工作無法啟動"
fi
```

失敗會重試，所以同一個請求送兩次也不能出問題。要跑好幾個小時的工作，用
`release --after 2h "job 881 執行中，檢查結果"` 結束，不要一直占著 worker。這時 ticket 不再計入 Batonworks 的設備名額。

## 遇到問題

| 看到的狀況 | 怎麼處理 |
|---|---|
| `not logged in` | 在自己的終端機做步驟 2 |
| 只有 Codex 出現 `cannot reach …` | 做步驟 3 的網路設定，並使用 DNS 名稱 |
| Codex 出現 `bwrap: … Operation not permitted` | sandbox 起不來。Ubuntu 24.04 限制了它需要的 user namespace，請找管理員處理。Codex 可能會問要不要在 sandbox **外面**執行，你按同意就是同意這件事 |
| Claude Code 還是每次都問 | agent 用 `&&` 或 `cd` 把指令串在一起，或路徑跟規則不同 |
| `you no longer hold T-12` | 持有權到期，或你在別處接管了。先停下來，用 `batonworks show T-12` 看狀況 |
| `cannot write Batonworks state` | 把 `BATONWORKS_STATE_DIR` 設成工具可以寫入的資料夾 |
| agent 沒有用這個 skill | 直接說「用 batonworks-tickets skill」。Codex 可以在 `AGENTS.md` 加那一行 |
| 憑證錯誤 | 把 `SSL_CERT_FILE` 指到公司的 CA 憑證檔。不要關掉驗證 |
