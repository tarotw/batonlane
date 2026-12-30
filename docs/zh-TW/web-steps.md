# 在網頁上執行步驟

[English](../en/web-steps.md) · 相關：[從 OpenCode 執行](opencode.md)、[建立工作流](builder.md)、[技術文件](technical.md)

使用者可以直接在網頁上，和 Batonlane 的 agent 一起完成步驟，不需要自己的 agent。同一張 ticket 還是可以交給 Claude Code、Codex 或
OpenCode，也可以再接回網頁。

- [使用者怎麼用](#使用者怎麼用)
- [設定](#設定)
- [連接（connections）](#連接connections)
- [skill 要寫什麼](#skill-要寫什麼)
- [對方系統怎麼確認是誰](#對方系統怎麼確認是誰)
- [設定項目](#設定項目)
- [一定成立的規則](#一定成立的規則)
- [目前的限制](#目前的限制)

## 使用者怎麼用

1. 開始一條工作流，就會直接進入第一步。同事交給你的步驟在「首頁」，按**在這裡執行**。
2. agent 會先讀這一步的說明、skill 和前面的交接，然後開始。它寫的字會即時出現，用了哪些工具也看得到。點開工具可以看送出什麼、傳回什麼。
3. **隨時可以插話。** 它工作時你寫的內容，會在它下一次思考前送到。**中斷**可以讓它停下來。
4. **要更動其他系統之前，它會先問你。** 卡片會用一句話說明要做什麼，並列出實際會送出的內容。可以全部核准，也可以只核准幾項，並說明其他項為什麼不要。
5. 最後會出現這一步的結果，讓你閱讀和修改。按鈕上會寫接下來怎麼走：做下一步、交給同事，或送給別人審核。

**附上檔案**可以把自己電腦上的檔案加到這一步，agent 讀得到文字檔、PDF、`.xlsx`、`.docx` 和 `.pptx`。

**這一步要你提供資料時**（例如 log 檔），頁面會先列出[欄位](builder.md#檔案與欄位)，給齊之後 agent 才開始。之後還可以修改。

**長時間的工作**（例如跑一整晚的測試）不需要有人守著。頁面會顯示正在等什麼，可以直接關掉，結束後 agent 會自己接著做。
如果接下來有動作要核准，它會等你回來。

**先交還**會把步驟讓給別人，並附上你或 agent 寫的說明。對話會留著，之後可以回來繼續。等你超過四小時的步驟會自動交還，
但還在等長時間的工作時不會。

**在網頁和自己的 agent 之間切換：** 步驟在你的 agent 手上時，用「移到這裡執行」接過來。反過來，就叫你的 agent 接手這一步。它會拿到檔案、
已經對其他系統做過哪些更動，以及還有什麼在執行，但拿不到對話。想多交代一些，請先用「先交還」寫下說明。

**由人動手做的步驟**沒有對話。卡片上會請你選結果是哪一種（如果工作流有列）、寫下做了什麼，並附上下一個人需要的檔案。

**前面做錯了？** 「退回較早的步驟」會列出可以退到哪裡，工作流事先寫好的排在前面。那一步和之後的步驟都會重做。審核的人也能這樣退。

## 設定

1. 接上能使用工具的[語言模型](builder.md#語言模型)。
2. 建立一把金鑰，Batonlane 用它簽署「是誰在呼叫」：

   ```sh
   mkdir -p connections
   openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out connections/key.pem
   sudo chown 10001 connections/key.pem && sudo chmod 400 connections/key.pem   # 容器裡的使用者
   ```

3. 依照下一節寫好 `connections/connections.yaml`，並在 `.env` 設定：

   ```sh
   BATONLANE_CONNECTIONS_FILE=/connections/connections.yaml
   BATONLANE_SIGNING_KEY_FILE=/connections/key.pem
   ```

   Compose 會掛載 `./connections`，或 `BATONLANE_CONNECTIONS_PATH` 指定的資料夾。Kubernetes 請把兩個檔案放進 secret，寫法見 manifest。
   所有 server 要用同一把金鑰。

想用虛構的系統試試看，把 `BATONLANE_LLM_*` 寫進 `.env` 再啟動 demo，就能在網頁上從頭到尾執行
[build-check](../../examples/workflows/build-check.yaml) 這條工作流。

## 連接（connections）

每個系統都是一個走 HTTP 的 [MCP](https://modelcontextprotocol.io) server。每個欄位的說明在
[`examples/connections.yaml`](../../examples/connections.yaml)：

```yaml
- name: lab
  title: 測試機台           # 大家怎麼稱呼它
  description: 測試機台、測試執行與 log
  url: https://lab.example.com/mcp
  identity: signed          # 或 service，再用 token_env 指定存放 token 的環境變數
  projects: [website]        # 不寫就是全部
  limit: 4                  # 所有人合計，同時最多幾個呼叫
  tools:
    list_benches: read      # 不用問就能使用
    start_run: confirm      # 每一次都要由人核准
  labels:                   # 每個工具做什麼，用同事看得懂的話寫
    list_benches: 找空的機台
    start_run: 開始一次測試
```

- **`title` 和 `labels` 用同事的語言寫。** 核准之前看到的就是這些字，例如「測試機台：開始一次測試」。沒寫的話，會顯示工具和連接的名稱。

- **沒有列出來的工具，對 agent 來說就不存在。** 對方系統新增工具時，你加進來之前都不會有影響。
- **長時間的工作：** 用 `jobs` 說明哪個工具會啟動它、哪個工具可以查狀態：

  ```yaml
  jobs:
    start_run: { id: run_id, status: run_status, done: [finished, failed], every: 60, hours: 48 }
  ```

  server 會拿 `start_run` 傳回的 `run_id` 去呼叫 `run_status`，直到 `state` 是 `done` 其中之一，過程中不會呼叫模型。
  連續十次沒有回應，或超過 `hours`，就會告訴 agent。這些工具必須傳回 JSON 物件。
- 哪些算 `read` 由你決定。只要會改變任何東西，就設成 `confirm`。
- 修改檔案後立即生效。檔案有錯時，需要連接的步驟都不能開始，頁面會說明原因。

**要收檔案的工具**：agent 會在參數裡寫檔案的編號，由 Batonlane 換成內容，再送給 MCP server。`batonlane-file:A-7` 換成 base64，
`batonlane-text:A-7` 換成文字，所以工具只要有一個字串參數就能收檔案。只能送同一個 case 的檔案，核准卡片上看到的是編號。

**只有 API 的系統**，前面要加一個小的 MCP server。有 OpenAPI 說明的話，用
[FastMCP](https://gofastmcp.com/integrations/openapi) 的 `FastMCP.from_openapi` 幾行就能完成。工具不要多，名稱和說明要讓同事看得懂。

## skill 要寫什麼

在 front matter 寫出需要哪些連接：

```yaml
---
name: bench-runner
description: 在測試機台執行測試並收集 log
metadata:
  batonlane-connections: lab issues
---
```

這裡只寫名稱，不寫網址。任何人都能發布 skill，所以不能由 skill 決定要把使用者的身分送到哪裡。skill 資料夾裡的其他文字檔，需要時會讀取。

不能在網頁執行的步驟，頁面會說明原因：skill 會執行 script（server 不執行 skill 裡的任何程式）、缺少連接或這個 project 不能用、
或這一步要由人動手做。這些步驟仍然可以用自己的 agent 執行。

## 對方系統怎麼確認是誰

使用 `identity: signed` 時，每個請求都帶著 `Authorization: Bearer <JWT>`，用你的金鑰簽署（ES256，RSA 金鑰則是 RS256）：

| claim | 內容 |
|---|---|
| `iss` | `BATONLANE_PUBLIC_URL`，沒設定時是 `batonlane` |
| `sub` | 使用者的帳號 |
| `aud` | 連接的 `audience`，沒寫就是 `url` |
| `iat`、`exp` | 五分鐘內有效 |
| `ticket` | 哪一個步驟 |

對方系統必須檢查簽章、`iss`、`aud` 和 `exp`，再決定這個人能做什麼。公鑰在 `/.well-known/jwks.json`。
[`examples/made_up_systems.py`](../../examples/made_up_systems.py) 的 `caller` 用十行左右示範。

使用 `identity: service` 時，對方系統看到的都是同一個帳號。確認卡會標示這一點，誰核准了什麼只有 Batonlane 的歷史知道。

## 設定項目

| 變數 | 預設 | 用途 |
|---|---|---|
| `BATONLANE_CONNECTIONS_FILE` | | 連接的清單 |
| `BATONLANE_SIGNING_KEY_FILE` | | PEM 格式的私鑰，P-256 或 2048 bits 以上的 RSA |
| `BATONLANE_RUN_CONCURRENCY` | 16 | 一台 server 同時思考幾個步驟 |
| `BATONLANE_RUN_MAX_CALLS` | 30 | 呼叫模型幾次後要停下來問使用者 |
| `BATONLANE_RUN_OPEN` | 5 | 一個人最多同時開幾個步驟 |
| `BATONLANE_RUN_WAIT_HOURS` | 4 | 步驟等使用者多久 |
| `BATONLANE_RUN_HISTORY` | 200000 | 對話超過這個字元數後，給模型看的舊結果會縮短，需要時它仍可查閱全文 |
| `BATONLANE_CALL_SECONDS` | 120 | 對連接的單次呼叫最多幾秒 |
| `BATONLANE_LLM_STREAM` | 1 | gateway 不支援 streaming 時設為 `0` |

## 一定成立的規則

- **只有在瀏覽器登入的本人能開始、插話和核准。** 連接的 agent 用它的 token 做不到。
- **你看到什麼，就送出什麼。** 顯示卡片時參數已經存下來，之後模型改不了。
- **更動不會自己重做。** 更動送出途中 server 當掉，或沒有收到回應時，頁面會說明無法確定有沒有送達。由你查看後選擇：已經完成了、再做一次，或不要做。
- **重新啟動不會遺失進度。** 另一台 server 會從最後一個完成的呼叫接著做。
- 步驟被接走後（例如被自己的 agent 接手），原本的頁面就不能再更動任何東西。
- 每一次更動和核准的人，都記在案件的歷史裡。
- 帳號在目錄裡被停用後，他的步驟會在下一次回答時停止。

## 目前的限制

- 長時間的工作有沒有結束，只能由 Batonlane 定時去問，對方系統不能主動通知。
- 工作結束或需要核准時，不會在頁面以外的地方通知，打開頁面才看得到。
- 對話太長時，舊的工具結果會縮短，你和 agent 寫的內容不會。對話非常長時仍可能超過模型的上限。
- 其他系統傳回的文字，可能藏有針對 agent 的指示。它不能核准任何事，但可能誤導你，所以請看清楚卡片內容。
- 只用假模型測試過，還沒有用真的模型測試。
