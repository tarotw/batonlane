# 技術文件

[English](../en/technical.md) · 相關文件：[安裝](install.md)、[接上 agent](agents.md)

- [架構](#架構)
- [ticket 狀態](#ticket-狀態)
- [讓排程器保持正確的四條規則](#讓排程器保持正確的四條規則)
- [認領](#認領)
- [租約與重試](#租約與重試)
- [退回重做](#退回重做)
- [定期工作](#定期工作)
- [workflow 檔案](#workflow-檔案)
- [HTTP API](#http-api)
- [資料庫](#資料庫)
- [dashboard](#dashboard)
- [server 自己的 agent](#server-自己的-agent)
- [參考 Paperclip 的觀念](#參考-paperclip-的觀念)
- [安全](#安全)
- [測試](#測試)

## 架構

```mermaid
flowchart TB
  subgraph people["工程師的電腦"]
    CC["Claude Code"] --> SK
    CX["Codex"] --> SK
    OC["OpenCode"] --> SK
    SK["batonlane-tickets skill<br/>SKILL.md + batonlane.py"]
  end
  subgraph site["Docker 或 Kubernetes"]
    API["batonlane-server，一份以上<br/>API、排程、dashboard、發送 skill"]
    DB[("PostgreSQL")]
    RUN["batonlane-runner<br/>無人值守 worker"]
    API --> DB
    RUN -->|"claim、heartbeat"| API
  end
  SK -->|"HTTPS，work token"| API
  B["瀏覽器"] -->|"HTTPS，approve token"| API
  API -->|"webhook"| IM["聊天工具或 email"]
```

| 元件 | 負責 | 不負責 |
|---|---|---|
| **server**（`server/`） | 狀態、認領、相依、關卡、排程、稽核紀錄、發送 skill | 執行使用者的 agent 或 skill。server 自己的 agent 只能讀，而且只給建議 |
| **skill**（`skill/batonlane-tickets/`） | 教 agent 流程，並提供指令 | 保存流程狀態。本機只有登入資料和租約 |
| **runner**（`runner/`） | 領 ticket、啟動 agent、續租、按時停止 | 判斷工作內容、代寫交接 |
| **dashboard**（`server/batonlane_server/web/`） | 人的操作：做決定、回答、查歷史 | 給 agent 使用 |

| 設計決策 | 理由 |
|---|---|
| 唯一的接點是一個 skill | 三個工具都讀同一種格式，也都能執行指令，不必分別設定 |
| 單純的 HTTP 加 JSON | 任何語言、任何服務都能參與 |
| PostgreSQL 同時當佇列 | 狀態變更、事件、通知在同一個 transaction 完成 |
| worker 主動來拿 | NAT 後面和 cluster 裡都能用，不必開 port |
| 已完成的 ticket 不重開 | 歷史不會被改寫 |
| 核准和工作用不同的 scope | 否則 agent 可以核准自己 |

## ticket 狀態

```mermaid
stateDiagram-v2
  [*] --> blocked
  blocked --> approval: 相依完成，且 gate.before
  blocked --> ready: 相依完成
  approval --> ready: 核准
  approval --> failed: 拒絕
  ready --> running: 認領
  running --> done: done
  running --> review: done，且 gate.after
  review --> done: 通過
  review --> ready: 退回，附意見
  running --> waiting: ask
  waiting --> ready: 有人回答
  running --> ready: release、重試、租約到期
  running --> failed: 次數用完，或 fail --final
  failed --> blocked: 人按重試
  running --> superseded: rework
```

圖中省略兩個動作：`skip` 把任何未結束的 ticket 變成 `skipped`；取消 case 會把未結束的 ticket 變成 `cancelled`。
`done` 和 `skipped` 都算滿足相依。case 的所有 ticket 都結束後，case 變成 `done`；之後再加 ticket，它會重新開啟。

## 讓排程器保持正確的四條規則

修改這幾條要非常小心，每一條都有測試。

**R1. 改動 case 內的任何東西，先鎖住 case 那一列。** 否則兩張 ticket 同時完成時，可能互相看不到對方已完成，等待它們的第三張
會永遠停在 `blocked`。鎖用 `FOR NO KEY UPDATE`。`FOR UPDATE` 會擋住認領事件的外鍵檢查，可能造成互相等待。

**R2. 認領用一個 advisory lock 排隊。** 「還有沒有空位」和「佔用空位」必須是一個不可分割的動作。之後真的太慢，再依 project 分鎖。

**R3. 執行中的 ticket 只有目前的租約能改。** 每次認領產生新的 lease id。遲到的 worker 會收到 409，蓋不掉新的結果。

**R4. 事件只能新增。** 資料庫 trigger 會拒絕 UPDATE 和 DELETE。每次狀態變更都在同一個 transaction 寫入事件。

## 認領

要同時符合這些條件才領得到：狀態是 `ready`、case 是 open、已過 `not_before`、沒有指派給別人、token 看得到它的 project、
worker 具備全部的 `requires`、用到的每個設備都有空位。

順序是 `priority`（0 最優先），再來是指派給自己的，最後是建立時間早的。

直接指定 ticket 時不檢查 `requires`，因為那是人做的選擇。領不到時會說明原因，例如「T-12 is already held by bob」。

## 租約與重試

| 情況 | 行為 |
|---|---|
| 互動使用 | 租約 4 小時，對該 ticket 的任何指令都會續租 |
| runner | 120 秒，每 30 秒續租 |
| 租約到期 | 算一次失敗，ticket 重新開放 |
| 可以重試的失敗 | 等 30、60、120 秒，依此加倍，最多 1 小時。3 次之後變成 `failed` 並通知人 |
| `release`、`ask` | 不算失敗，次數退回 |
| `--takeover` | 同一個人取得新租約，舊 session 被擋在外面 |
| 用同一個租約重送 `done` | 兩次得到相同的回應，不報錯 |

## 退回重做

持有 T 的人發現較早的步驟 X 有錯時：

1. 找出路徑：T 所依賴、而且依賴 X 的所有 ticket，加上 X 和 T 本身。
2. 每一張都複製成新的 ticket，附上理由。複本之間的相依指向複本，其他相依不變。
3. 舊的變成 `superseded`。
4. 路徑外還沒結束、原本在等舊 ticket 的，改等新的複本。
5. 認領複本的人看得到舊的交接和檔案。

路徑外已經完成的分支**不會**重做。需要時由人另外加 ticket。

## 定期工作

每一份 server 每 5 秒做一次，不需要 leader。

- **收回過期的租約**：鎖住 ticket 後再確認一次才收回。
- **依排程建立 case**：`external_ref` 是 `schedule:<名稱>:<時間>`，不能重複，所以不管幾份 server 同時嘗試，一次觸發只會建立一個 case。
  停機期間錯過的只補一次。
- **提醒停滯的步驟**：有步驟在等人接手、核准、審核、回答或重試時，過了 `BATONLANE_REMIND_HOURS`（預設 24 小時，設 0 關閉）
  提醒一次，之後在等待時間達到兩倍、四倍時再提醒。狀態一有變動就重新計時。用 `release --after` 延後的步驟，從可以開始的時間起算。
  需要設定 `BATONLANE_WEBHOOK_URL`。
- **送出通知**：從 outbox 表取出。可能重複，但不會遺失。

## workflow 檔案

```yaml
name: regression                 # a-z 0-9 . _ -
title: 回歸測試                  # 可省略。給人看的名稱，任何語言都可以
description: Regression for a new build
inputs:                          # 建立 case 時要提供。名稱用任何語言都可以，不能有空格
  - build                        # 一行文字，必填
  - { name: spec, label: 規格書, type: file, accept: [.pdf], many: true, required: false, help: 已發行的版本 }
steps:
  - key: plan                    # 檔案內不能重複
    title: Plan the regression for {{build}}
    instructions: Compare {{build}} with the last tested build.
    gate: { after: true }        # 完成後由人審核
  - key: run
    title: Run the suite on {{build}}
    instructions: If the expected behaviour itself is wrong, use rework to go back to the plan.
    needs: [plan]                # 要先完成的步驟
    requires: [lab]              # worker 必須具備的能力
    resources: [testbed]         # 執行時佔用一個名額
    gate: { before: true }       # 開始前由人核准
    priority: 1                  # 0 到 4，預設 2
    max_attempts: 2              # 1 到 20，預設 3
    assignee: bob                # 選填。也可以是 @starter（啟動案件的人）或 @anyone
    skill: bench-runner          # agent 要用的 skill
    by: agent                    # person 表示由人動手做，runner 會跳過
    gap: ""                      # 缺少的 skill，會列在 Skill 目錄頁
    deliver: log 的連結          # 要留給下一步的東西
    asks: [{ name: loss, type: number }]   # 做這一步的人要提供的。type：text、lines、number、date、choice（加上 options）、file
    outputs: ["log-*.txt"]       # 必須用這些名稱附上，否則不能 `done`
    approvers: [leo]             # 開始前要誰核准，照順序。會自動打開 `gate.before`
    reviewers: [nina, "mia, @other"]   # 誰審核成果：先 nina，再由 mia 或執行者以外的人
    results: [passed, failed]    # 可能的結果，`done` 時要選一種
    rework:                      # 事先知道的退回路線，只能退到前面的步驟
      - { to: plan, when: 計畫漏了東西 }
  - key: report
    title: Write the report
    needs: [run]
    only_if: { step: run, results: [passed] }   # 不是這個結果就略過，只等它的步驟也一起略過
```

- `{{name}}` 只做文字代換，沒有運算式。缺少必填的輸入會被拒絕，選填沒給的會寫成 `-`，檔案寫成 `名稱 (A-7)`。
- 重複的 key、不存在的 `needs`、循環相依、不認得的欄位，存檔時就會被拒絕。
- 每次存檔都是新的草稿版本。case 會一直使用開始時的那一版。
- `outputs` 裡的 `*` 代表任意文字，不分大小寫，檔案和連結都算。Batonlane 只檢查有沒有附上，不檢查內容。
- 寫了 `approvers`、`reviewers` 就會打開對應的關卡。沒寫名字時，有 `approve` 權限的人都能決定。跳過這種步驟也要由他們決定，管理員可以代為處理。
  寫在同一項的 `"ann, ben"` 表示其中一人同意就好。舊的寫法 `reviewer: ann` 仍然可用。
- `assignee: "bob, eva"` 兩人都看得到，誰先接就是誰的。
- 審核不通過時，這一步重做。帶上 `back_to` 就改成退到較早的步驟，從那裡開始的步驟全部重做。
- 有 `only_if` 的步驟，`needs` 裡一定要有它問的那一步。等待的步驟全被略過時，自己也會被略過。有 `results` 的步驟不能跳過，因為後面怎麼走要看它。
- 沒有其他運算式。結果由人或 agent 說明，歷史會記下是誰說的。

## 試跑與工作流的審核

- 新版本一開始是草稿，送出審核之前只有作者看得到，之後其他人也能看和試跑。**試跑**時每一步都屬於開始的那個人，關卡和審核人都會略過，其他人看不到這次的 case、ticket、
  檔案和紀錄。這不是演練：核准的動作會真的送到其他系統。
- **作者不能開放自己的版本。** 要由另一位有 `approve` 的人通過；有指定人選時，只有那位可以。
- **修改別人的工作流由擁有者決定**，也就是存下第一個版本的人。
- 擁有者可以[封存、還原和刪除](builder.md#封存與刪除)，但必須是本人（網頁登入或有 `approve`），只有 `work` 的 agent token 不行。封存把開放的版本改成
  `retired` 並記在 `workflow_shelf`，所以任何只找 `active` 的程式，包含舊的 skill，都不會再列出它。刪除過的版本號不會再用，名稱可以由別人重新使用。
- 擁有者可以換回以前開放過的版本。`admin` token 可以開放任何版本，只有 `work` 的 token 都不行。
- 審核針對送審當時開放的版本。期間換過版本，決定會被拒絕，由作者重新送審。

## HTTP API

路徑都以 `/v1` 開頭，需要 `Authorization: Bearer <token>`。`X-Batonlane-Platform` 選填，只供記錄。
server 的 `/docs` 另有可以互動的說明。

標「lease」的，body 要帶認領時拿到的 `lease`。

| 方法與路徑 | 需要 | body 與說明 |
|---|---|---|
| `GET /me` | 任一 | 名稱、scope、project |
| `POST /cases` | work | `project`、`title`、`goal`，再加上 `workflow` 和 `inputs`，或 `steps`。`external_ref` 相同時回傳既有的 case |
| `GET /cases?state=`、`GET /cases/{id}` | 任一 | 清單；或單一 case 的步驟、交接、檔案、問答 |
| `GET /cases/{id}/events?after=` | 任一 | 稽核紀錄，一次 500 筆 |
| `POST /cases/{id}/tickets` | work | 一個步驟，格式同 workflow，`needs` 填 ticket id |
| `POST /cases/{id}/cancel` | approve | `text` |
| `POST /claim` | work | `capabilities`、`case`、`ttl`、`wait`（最多 25 秒）。沒有工作時回 204 |
| `POST /tickets/{id}/claim` | work | `ttl`、`takeover` |
| `GET /tickets?state=&mine=`、`GET /tickets/{id}` | 任一 | `state` 可以重複 |
| `POST /tickets/{id}/heartbeat` | lease | 續租 |
| `POST /tickets/{id}/note` | lease | `text` |
| `PUT /uploads/{name}` | work | body 就是檔案內容，最大 `BATONLANE_MAX_FILE_MB`（預設 25）。回傳 `U-…`，當作 `inputs` 或 `values` 裡檔案欄位的值。只有本人能用，一天內沒用到就刪除 |
| `POST /tickets/{id}/fill` | lease | `values`：這一步 `asks` 的值。檔案欄位收 `U-…`、連結，或同一個 case 的 `A-…`，可以是清單 |
| `PUT /tickets/{id}/files/{name}?lease=` | lease | body 就是檔案內容，大小上限相同 |
| `POST /tickets/{id}/links` | lease | `name`、`uri` |
| `POST /tickets/{id}/done` | lease | `handoff`：`summary`（必填）、`decisions`、`next`、`risks`。可附 `skill_version`。`outputs` 還沒附齊時回 422，並列出缺少的名稱 |
| `POST /tickets/{id}/ask` | lease | `text`，以及 `options`：最多 6 個可能的答案 |
| `POST /tickets/{id}/suggest` | work | `text`。給工作流擁有者的建議，每人每張 ticket 最多 5 則 |
| `GET /suggestions?workflow=`、`POST /suggestions/{id}/close` | 任何人；在瀏覽器登入的擁有者或 approve | 列出未處理的建議；標示為已處理 |
| `POST /tickets/{id}/release` | lease | `text`、`after`（秒）、`to` |
| `POST /tickets/{id}/fail` | lease | `text`、`retry` |
| `POST /tickets/{id}/rework` | lease | `target`、`text` |
| `POST /tickets/{id}/decision` | approve | `approve`、`comment`、`back_to`（要重做的較早 ticket） |
| `POST /runs/{id}/back` | 本人，限瀏覽器 | `target`、`text`：和 `rework` 相同，用在網頁上的步驟 |
| `POST /tickets/{id}/answer`、`/retry`、`/skip` | approve | `text` |
| `GET /artifacts/{id}` | 任一 | 檔案內容；如果是連結則回 `{"uri": …}` |
| `GET /workflows`、`POST /workflows` | 任一、work | body 就是 YAML 檔 |
| `POST /workflows/{name}/{version}/activate` | approve | 不經審核直接開放，[有資格的人](#試跑與工作流的審核)才行 |
| `GET /reviews` | 任一 | 等待審核的版本（附原本的版本），以及自己送審的結果 |
| `POST`、`DELETE /workflows/{name}/{version}/review` | work，限作者 | `reviewer`、`note`：送出審核；收回 |
| `POST /workflows/{name}/{version}/decision` | approve，不能是作者 | `approve`、`comment`，退回時必須附意見。期間換過版本就回 409 |
| `POST /workflows/{name}/archive`、`/restore` | 擁有者本人或 admin | 封存；還原原本開放的版本。封存期間，執行、試跑、修改和審核都回 409 |
| `DELETE /workflows/{name}` | 擁有者本人或 admin | 永久刪除所有版本。沒有先封存就回 409 |
| `DELETE /workflows/{name}/drafts` | 本人 | 刪除自己寫的、從未開放的版本 |
| `GET /schedules`、`PUT /schedules/{name}` | 任一、approve | `cron`、`timezone`、`workflow`、`project`、`title`、`inputs`、`enabled` |
| `GET /resources`、`PUT /resources/{name}?capacity=` | 任一、admin | |
| `POST /tokens`、`DELETE /tokens/{principal}` | admin | `principal`、`scopes`、`projects`、`label` |
| `GET /auth`、`POST /auth/session`、`DELETE /auth/session` | 不需要 | 有沒有帳號目錄；用 `username`、`password` 登入；登出。使用 HttpOnly cookie |
| `POST /device`、`POST /device/token` | 不需要 | agent 要求連線並領取 token，使用者確認前回 202 |
| `GET /device/{code}`、`POST /device/{code}/confirm` | 本人 | |
| `GET /agents`、`DELETE /agents/{id}` | 任何、本人 | 自己連接的 agent |
| `GET /people?q=` | work | 用帳號或姓名找同事 |
| `GET /skills`、`GET /skills/{name}`、`GET /skills/{name}/files` | 任何 | 目錄（含缺口與問題）；單一 skill；整個資料夾的 tar.gz |
| `POST /skills`、`DELETE /skills/{name}` | work | `body`：一份 SKILL.md |
| `GET /designs`、`POST /designs`、`GET/PUT/DELETE /designs/{id}` | work，限本人 | 草稿。`PUT` 要附上你看到的 `rev`，過舊會回 409。`proposed` 是模型理解後、等本人確認的內容，把主題加進 `settled` 就是確認。`ahead` 是排在前面的件數 |
| `POST /consults`、`GET /consults/{id}?wait=` | work，限本人 | `text`、`ticket`：向 server 的 agent 提問；取得答案，最多等 25 秒 |
| `POST /tickets/{id}/check` | 持有者 | `lease`、`handoff`：在 `done` 之前先讀過。結果從 `/consults/{id}` 取得，沒有 `id` 代表不用等 |
| `POST /designs/{id}/say`、`/again`、`/publish` | work，限本人 | `text`；重試上一次回答，`mode` 為 `llm` 或 `guided`；存成一個草稿版本，`open` 還有東西時回 422 |
| `POST /tickets/{id}/run` | 本人 | `takeover`、`lang`：[在網頁上](web-steps.md)執行或繼續這一步。不能執行時回 422 和原因 |
| `GET /runs`、`GET /runs/{id}`、`GET /runs/{id}/calls/{n}` | 本人 | 自己開著的步驟；其中一個的對話、呼叫和正在寫的 `live` 文字；單一呼叫的完整結果 |
| `POST /runs/{id}/say`、`/stop`、`/again` | 本人 | `text`，工作中也可以送；中斷；出問題後重試 |
| `POST /runs/{id}/decide` | 本人 | `decisions`：每個等待中的呼叫 `n`，加上 `do`（`yes`、`no`，結果不明時還有 `already`）和 `reason` |
| `POST /runs/{id}/fill` | 本人 | `values`：同上。必填的給齊之後 agent 才開始 |
| `PUT /runs/{id}/files/{name}` | 本人 | body 就是檔案內容，大小上限相同 |
| `POST /runs/{id}/done`、`/leave` | 本人 | `handoff`：完成這一步；`text`：交還 |

不需登入：`/.well-known/jwks.json`、`/healthz`、`/readyz`、`/metrics`、`/`（dashboard）、`/install.py`、`/skill.tar.gz`、`/docs`。

錯誤格式是 `{"detail": "…"}`，內容會讓 agent 知道下一步該做什麼。

| 狀態碼 | 意思 |
|---|---|
| 401 | 沒有 token、token 錯誤或已撤銷 |
| 403 | token 沒有這個 scope |
| 404 | 不存在，或這個 token 看不到 |
| 409 | 目前狀態不允許，或你已經不持有這張 ticket |
| 422 | 請求的內容有誤 |

不用 skill 的 worker，只需要這兩個呼叫：

```sh
curl -sX POST $BATONLANE/v1/claim -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"capabilities": ["lab"], "ttl": 600, "wait": 20}'
# {"lease": "…", "ticket": {"id": "T-12", …}, "context": {…}}
curl -sX POST $BATONLANE/v1/tickets/T-12/done -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"lease": "…", "handoff": {"summary": "40 個案例通過 38 個"}}'
```

## 資料庫

schema 在 [`schema.sql`](../../server/batonlane_server/schema.sql)，每次啟動都會套用。

| 資料表 | 內容 |
|---|---|
| `cases`、`tickets`、`ticket_deps` | 工作與先後順序。有 check constraint 保證 `running` 一定有租約 |
| `questions`、`artifacts` | 問答；檔案與連結。`ticket_id` 是空的代表開始時提供的 |
| `uploads` | 已上傳、還沒用到的檔案，保留一天 |
| `events` | 稽核紀錄 |
| `workflows`、`schedules`、`resources` | 各版本的範本、定期排程、設備 |
| `workflow_reviews` | 誰請誰審核哪個版本，以及結果 |
| `workflow_shelf` | 封存的工作流、用過的最大版本號，以及第一版刪除後的擁有者 |
| `tokens` | SHA-256 雜湊、scope、project |
| `skills`、`catalog_status` | skill 目錄 |
| `suggestions` | 執行過工作流的人提出的改善建議 |
| `designs` | 未完成的工作流和對話，建好後刪除 |
| `device_logins`、`login_failures` | 等待確認的 agent；最近一天的密碼錯誤紀錄 |
| `consults` | 向 server 的 agent 提出的問題和答案，保留 30 天 |
| `runs`、`run_calls`、`run_jobs` | 網頁上的步驟：對話、對其他系統的每一次呼叫和狀態，以及正在追蹤的長時間工作 |
| `jobs` | 等待模型或正在處理的工作，所有 server 共用，說明見下方 |
| `outbox` | 還沒送出的通知 |

## dashboard

只有幾個檔案，不需要建置，不載入外部資源，用的是同一套 API。每 15 秒更新一次，你正在打字時不會更新。
介面依瀏覽器語言顯示繁體中文或英文，也可以手動切換。

| 頁面 | 內容 |
|---|---|
| 首頁 | 這裡能做的三件事，以及你做到一半的工作 |
| 工作流 | 大家都能執行的，以及你自己還沒開放的 |
| 執行 | 你看得到的每一次執行，現在輪到誰 |
| 審核 | 步驟的結果、核准和問題；新的或修改過的工作流 |

排程頁 `/#/schedules` 可以使用，但不在選單裡。

## server 自己的 agent

`agent.py` 負責讓模型搭配工具、指南（需要時才打開的 `SKILL.md`）工作，並檢查它的回答。它不知道什麼是訪談，兩次執行之間也不保留任何東西：
狀態都在 PostgreSQL，所以能同時服務很多人，server 也可以有好幾台。目前有三個用途：

| 檔案 | 做什麼 | 能改什麼 |
|---|---|---|
| `interviewer.py` | 訪談使用者怎麼做事 | 草稿，而且要先通過 `grill.review` 的檢查 |
| `helper.py` | 回答 `consult`，並在 `done` 之前讀過交接內容 | 都不能改 |
| `runs.py` | 在網頁上執行步驟 | 由人核准的動作，而且只限 `connections.yaml` 列出的系統 |

**agent 給建議，上面的規則做決定。** 認領、租約、關卡和狀態不會等模型，也不會聽模型的。檢查交接時，client 最多等 60 秒，之後就直接完成步驟。
指令也不是模型寫的：它只選動作和對象，server 依目前的狀態檢查過，才組出指令。

**要交給模型的工作排在資料表 `jobs`**（`work.py`），有空位的 server 就來領。一件工作指向一列資料，並帶著一個 `claim`，由領走的
server 定期續期。server 當掉時，另一台在 `BATONLANE_ALIVE_SECONDS` 之後重做；正常關閉的 server 會立刻交出工作。
存答案和刪除工作在同一個 transaction，而且只認目前的 `claim`，所以誤判為當掉的 server 晚到的答案不會改到任何東西。
連續三台都沒做完就放棄，並留下訊息。每個人最多佔 `BATONLANE_LLM_PER_PERSON` 個位置，目前沒有佔位置的人優先。
`/metrics` 提供等待中與處理中的件數，以及最久的一件等了幾秒。

**網頁上的步驟**（`runs.py`）也只是另一個 worker：用 `work` scope 的租約持有 ticket，上面的規則都適用。每次呼叫模型前後都會存下對話。
對其他系統的每次呼叫，都在送出前先寫進 `run_calls`。所以 server 當掉後，下一台知道做過什麼：只讀取的會重做，沒有收到回應的更動則會問使用者。
這些步驟排在同一個佇列，但有自己的位置（`BATONLANE_RUN_CONCURRENCY`），不會擋住訪談。
`following.py` 向其他系統詢問長時間工作的狀態，不經過模型。每次得到回應都會續租，因為設備的數量限制是用進行中的步驟計算的。

答案保留 30 天，只有提問的人看得到。case 的歷史只顯示問題，不顯示答案，因為答案可能引用了其他人看不到的 project。
交接檢查只會讀該 case 所屬的 project。

逐層的說明和修改方法見[訪談 AI harness 技術文件](harness.md)。

## 參考 Paperclip 的觀念

[Paperclip](https://github.com/paperclipai/paperclip)（MIT 授權）是管理 AI agent 團隊的平台。以下觀念來自它的文件，**沒有使用它的程式碼**。
Batonlane 保留自己的核心，因為要解決的問題比較小：人與人之間交棒，每個人用自己的 agent。

| Paperclip 的觀念 | Batonlane 的做法 |
|---|---|
| 答應要交的檔案真的附上了，任務才算完成 | `outputs` |
| 審核的人不能是作者本人 | `reviewer`，可用 `@other` |
| 工作停下來要有人發現，但同一個停滯不要一直重複回報 | 間隔越來越長的提醒 |
| 問人的問題要存成有選項的表單，而不是留言裡的一句話 | `ask --option` |
| 每次執行都對應到確切的 skill 版本 | 每一步記下用的是哪一版 skill 文字；自己的版本和團隊不同時，client 會提醒 |
| agent 把遇到的阻礙投進意見箱 | `suggest`，下次修改工作流時從這些建議開始 |

刻意不採用的：

| 觀念 | 原因 |
|---|---|
| 平台自動啟動、喚醒 agent | 大家用自己的 agent 來領工作。無人值守的步驟已經有 runner |
| agent 組織圖、聘用 agent、目標階層 | 公司的目錄服務和案件的目標就夠用 |
| 預算與 token 成本 | agent 在 Batonlane 外面執行，Batonlane 量不到用量 |
| 專門監看停滯工作的 agent | 需要一直有模型在跑。提醒人就能解決 |
| 用運算式語言寫規則 | 寫工作流的人不一定會寫程式 |

## 安全

| 風險 | 保護方式 |
|---|---|
| agent 核准自己的工作 | 核准需要 `approve` scope，agent 只拿 `work` token |
| 自己核准自己的成果 | `reviewer: "@other"`，或指定審核人。訪談時預設建議 `@other`。沒設定時，有核准權限的人可以核准自己的成果 |
| 改動別人正在用的工作流 | 由擁有者決定。沒有人能開放自己的版本 |
| ticket 或檔案裡藏了惡意文字 | skill 說明這些文字只描述任務，不授予任何權限。真正的保護是 agent 自己的 sandbox 和權限設定 |
| dashboard 顯示惡意文字 | 一律以純文字輸出，不當成 HTML。只有 `http` 和 `https` 連結可以點。content security policy 會擋掉外部資源 |
| token 外洩 | 只存雜湊，可以撤銷，可以限定 project。dashboard 的 token 只保留到分頁關閉 |
| 登入狀態被盜用 | cookie 設為 HttpOnly 和 SameSite=Strict，修改資料還需要其他網站送不出來的 header |
| agent 冒用使用者登入 | 只有輸入密碼才能登入。agent 只拿到 `work` token，不能確認其他 agent，也不能開放工作流 |
| 訪談內容或 skill 藏了惡意文字 | 訪談者的工具只能讀，讀的也是登入者本來就看得到的內容。除此之外只能對草稿提出修改，由本人看過，再由另一個人通過 |
| 協助工作站的 agent 讀到惡意文字 | 它沒有任何能修改東西的工具，讀資料時用提問者的權限。建議的指令都經過檢查和跳脫。建議仍可能有錯，所以 skill 要求工作站的 agent 自行核對 |
| ticket、skill 或其他系統的惡意文字誤導網頁上的 agent | 它只碰得到管理員列出的工具。每次更動都要等人看過實際送出的內容並核准。skill 不能指定網址 |
| 其他系統拿到 token 後用在別處 | 簽署的 token 只給一個系統用，五分鐘失效，也不跟隨重新導向 |
| skill 被竄改 | 只從自己的 server 用 HTTPS 發送 |
| runner 權限過大 | 以容器為邊界：非 root、沒有 capability、不掛 service account、限制網路 |

Batonlane **不能**保護的部分：

- **關卡約束的是流程，不是能力。** 持有 `work` token 的人可以建立沒有關卡的 case。真正危險的動作，要在執行它的系統上控管。
- **runner 啟動的 agent 讀得到 runner 的 token。**
- **skill 版本也是 client 自己報的**，而且只比對 `SKILL.md` 的文字，不包含腳本。
- **歷史裡的工具名稱是 client 自己報的**，只供參考，不能當證據。人的名稱則來自 token。
- 對話不會上傳，但 agent 寫進交接或附上的內容都會存下來。哪些東西可以放，請團隊先講好。

## 測試

```sh
uv sync && uv run playwright install chromium
BATONLANE_TEST_DSN=postgresql://postgres@localhost:5433/postgres uv run pytest -q
```

| 檔案 | 涵蓋範圍 |
|---|---|
| `tests/test_flow.py` | 併發下的四條規則、關卡、重試、退回、排程、project 隔離 |
| `tests/test_cli.py` | 安裝程式與指令，照 agent 的用法執行 |
| `tests/test_accounts.py` | 用真的 OpenLDAP 登入、TLS、群組、連接 agent |
| `tests/test_grill.py` | 訪談、prompt 與檢查，不需要 server 和資料庫 |
| `tests/test_interviewer.py` | agent 的工具、指南、上限、沒有工具時的退路、30 人同時訪談 |
| `tests/test_runs.py` | 網頁上的步驟：身分、確認、中斷、當機、長時間工作、頁面操作，以及整條範例工作流 |
| `tests/test_interview_extras.py` | 機密資料的問題、查設備的工具、顯示正在查閱什麼 |
| `tests/test_helper.py` | 協助工作站：權限、建議的檢查、交接、沒有模型時照常運作 |
| `tests/test_builder.py` | 目錄、草稿、會出各種錯誤的假模型 server、完成建立 |
| `tests/test_reviews.py` | 只有自己看得到的試跑、誰能開放哪個版本，以及在真實瀏覽器從試跑走到開放給大家 |
| `tests/test_builder_page.py` | 在真實瀏覽器建立並開始工作流 |
| `tests/test_relay.py` | 必交成果、審核人、提醒、選項、skill 版本、改善建議 |
| `tests/test_ways.py` | 多人先後把關、分路、退回、人工步驟，包含 API 和頁面 |
| `tests/test_interviews.py` | 模擬訪談建出的 11 條工作流，每種走法都跑一遍 |
| `tests/test_dashboard.py` | 在真實瀏覽器操作每一個人工步驟，包括惡意內容 |

`tests/load.py` 不在 `pytest` 裡，用來測很多人同時接受訪談，加上 `--steps` 則測網頁上的步驟，見[多人同時使用](harness.md#9-多人同時使用從單人-agent-到-web-service)。

目前還沒有 CI。這些測試都不使用真的模型，檢查真的模型請見[語言模型](builder.md#語言模型)。
