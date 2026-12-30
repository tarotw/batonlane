# 在網頁上建立工作流

[English](../en/builder.md) · 相關：[安裝](install.md)、[連接 agent](agents.md)

使用者說明自己怎麼做事，Batonlane 追問缺少的部分並對應 skill，最後得到一條任何人都能開始、交棒的工作流，用自己的 agent 或[在網頁上](web-steps.md)都可以。

- [使用者怎麼用](#使用者怎麼用)
- [用 LDAP 登入](#用-ldap-登入)
- [Skill 目錄](#skill-目錄)
- [語言模型](#語言模型)
- [教訪談者怎麼問](#教訪談者怎麼問)
- [沒有模型時怎麼試用和測試](#沒有模型時怎麼試用和測試)
- [訪談的運作方式](#訪談的運作方式)

## 使用者怎麼用

1. 用公司帳號**登入**。
2. **首頁 → 建立工作流**：回答問題。步驟會出現在對話旁邊的[流程圖](#流程圖)上，所有內容也能直接手動修改。「還沒決定」清單就是 Batonlane 接下來要問的事。
   每一題都附上建議的答案和理由，同意就按一下，不同意就自己寫。核准點、退回規則、每次要填的資料和機密資料談完後，會請你確認「這樣理解對嗎？」
3. 全部決定後按**完成**。這時還沒有其他人看得到這條工作流。
4. **開始試跑**：每一步都由你自己做，不用別人審核，也只有你看得到。不過你在其他系統核准的動作會真的執行。
5. **送出審核**，並指定請誰審。對方會看到所有步驟；如果是修改，會看到新舊對照。通過後同事都能執行，退回的話，原因會出現在你的首頁。
6. **執行**：[在網頁上](web-steps.md)一步一步做完。「首頁」會顯示現在輪到誰，「審核」列出同事需要你點頭的事。
   想用自己的 agent，就到「從自己的 agent 執行」安裝一次 skill，步驟見[從 OpenCode 執行工作流](opencode.md)。指令會顯示一組代碼，在網頁上確認即可。agent 會用你的名義工作，但永遠不能核准。

### 流程圖

圖上每個人一條泳道，連線表示誰把什麼交給誰。工作流、執行和審核的頁面都用同一張圖。想一次看完所有細節，就切換到**清單**。

| 建立工作流時 | |
|---|---|
| 點一個步驟 | 修改它的所有內容 |
| 把步驟拖到另一條泳道 | 改由那位同事負責 |
| 步驟上的 **+**：點一下，或拖到另一個步驟 | 在後面加一步，或把兩步接起來 |
| 指著連線 | 在中間插入一步，或移除這條連線 |
| **播放流程** | 依序播放：誰開始、誰交出什麼、哪裡要人決定。不會真的執行 |

執行時，圖會跟著實際狀況變化，不用重新整理：做完的步驟會把棒子沿著連線送到下一個人手上，等人決定的步驟會標出在等誰，被退回的工作會沿著另一條線回去。
**重播過程**會從頭播放這次執行的歷史紀錄。如果系統設定關閉了動畫，狀態一樣看得到，只是不會移動。

工作流有給人看的 `title`（可以用中文）、下指令用的短名稱 `name`，以及每次開始都要提供的 `inputs`。
每個步驟會記錄：

| 檔案裡的欄位 | 意思 |
|---|---|
| `skill` | agent 要用的 skill。同事如果沒有，用 `batonlane skills --install 名稱` 安裝 |
| `by: person` | 由人動手做。agent 會告訴使用者要做什麼，並記下結果。runner 會跳過 |
| `gap` | 缺少的 skill。所有缺口都列在「Skill 目錄」頁 |
| `assignee` | 帳號、`"bob, eva"`（這幾人誰有空誰做）、`@starter`（開始執行的人）或 `@anyone`（所有人誰有空誰做） |
| `deliver` | 要留給下一個人的東西 |
| `asks` | 做這一步的人要提供的資料，見[檔案與欄位](#檔案與欄位) |
| `outputs` | 必須附上的檔案或連結，沒附上就不能完成這一步 |
| `approvers` | 開始前要誰核准 |
| `reviewers` | 做完後要誰審核通過，後面才能繼續。這兩個清單裡的人都要同意，並照順序來。寫在同一行的 `"nina, mia"` 表示其中一人同意就好，`@other` 是執行者以外的人 |
| `rework` | 事先知道的退回路線：退到哪一步、什麼情況退。做這一步或審核這一步的人都能用 |
| `results` | 這一步可能有哪幾種結果，用來決定接下來怎麼走。由做這一步的人選 |
| `only_if` | 前面某一步是這些結果時才做，否則略過 |

### 檔案與欄位

工作流可以在兩個時間點向人要資料：**開始時**（`inputs`，後面每一步都能用），或**做到某一步時**（`asks`，那時才會有的東西，例如 log）。
訪談會問，你也可以自己改：點流程圖的**開始**，或點開一個步驟。

| 類型 | 用在 | 可以另外設定 |
|---|---|---|
| `file` 檔案 | 規格書、log、Excel 清單。可以拖放上傳，也可以貼連結或共用資料夾的路徑 | 格式 `accept`、可以給多個 `many` |
| `text`、`lines` | 一行文字、長文字 | |
| `number`、`date` | 數字、日期 | |
| `choice` 選項 | 答案固定是那幾種 | 選項 `options`、可以複選 `many` |

每個欄位都能設成可不填，並附上一句提示。必填的沒給，工作流不能開始，那一步也不能完成。

```yaml
inputs:
  - build                                    # 只寫名稱就是一行文字，和以前一樣
  - { name: spec, label: 規格書, type: file, accept: [.pdf, .docx], help: 從文件系統下載 }
steps:
  - key: measure
    title: 量測 {{build}}
    asks:
      - { name: log, label: 儀器 log, type: file }
```

- 說明裡寫 `{{spec}}` 會帶入檔名和編號，agent 就能打開它。做到某一步才有的 `{{log}}` 也能寫在後面的步驟裡。
- 在網頁上，agent 讀得懂文字檔、PDF、`.xlsx`、`.docx`、`.pptx`，圖片、掃描檔、`.doc` 和 `.xls` 不行。在你自己的電腦上，則看你的 agent 能開什麼。
- 單一檔案上限 25 MB，用 `BATONLANE_MAX_FILE_MB` 調整。檔案存在資料庫裡，所以很大的檔案請放在共用空間，再貼連結。
- 無人值守的 runner 不會領取有必填欄位的步驟，因為沒有人可以提供。

完整的例子：[spec-check](../../examples/workflows/spec-check.yaml)。

**工作流會越用越好。** 執行的人可以把遇到的阻礙告訴 agent，建議會出現在工作流頁面上。按「修改」時，Batonlane 會從這些建議開始對話，
處理完再按「已處理」。

**你可以設定什麼，執行時又會怎樣。** 下面每一項都可以在對話裡說，也可以點開步驟自己改，流程圖上都看得到：

| 在頁面上設定 | 流程圖上 | 執行時 |
|---|---|---|
| 開始前核准，一人或多人 | 步驟上緣的標籤 | 還沒全部同意之前，誰都不能開始這一步。多人時照順序 |
| 完成後審核，一人或多人 | 步驟下緣的標籤 | 最後一位同意之前，下一步不會打開 |
| 由誰做 | 泳道 | 其他人接不走。目錄裡沒有的帳號會被拒絕 |
| 交付內容、必須附上的檔案 | 步驟下方的標籤 | 沒附上檔案就不能完成 |
| 退回 | 虛線，並寫上原因 | 那一步和之後的步驟都重做，核准也重來 |
| 結果與「只在…才做」 | 虛線加上結果，也可能直接連到結束 | 只走選到的那條路，其他標示為「這次沒走到」 |

**誰能把工作流開放給大家：**

| 版本 | 要由誰通過 |
|---|---|
| 自己的工作流，不論新建或修改 | 另一位有 `approve` 權限的人：你指定的那位，沒指定就是任何一位 |
| 修改同事的工作流 | 擁有它的那位同事 |
| 換回以前開放過的版本 | 不用別人，擁有者按一下就好 |

通過之前，大家用的還是原本的版本。管理員可以開放任何版本。連接的 agent 只能存草稿。

### 封存與刪除

在「工作流」頁面的每一張卡片上，以及工作流自己的頁面右上角。只有擁有者和 `admin` 看得到按鈕。

- **封存**：不再使用、但想留著的工作流。之後沒有人能執行、試跑、修改或送審，agent 和 skill 也不會再列出它。頁面最下面的
  「已封存」可以隨時**還原**，回到原本的版本。等待中的審核會收回，還原後可以重新送出。
- **永久刪除**：先封存，才能刪除。所有版本都會消失，包含同事還沒開放的版本，無法復原。
- **刪除**：還沒開放給別人的版本不用先封存，直接刪除你自己寫的那幾版。大家正在用的版本不受影響。

**執行紀錄都會保留。** 每次執行都有自己的一份步驟，所以進行中的工作會照常做完，舊的紀錄也看得到。

用到它的排程：封存時會停住，並在排程頁面寫出原因，還原後從下一次開始恢復；刪除時會停用。

## 用 LDAP 登入

Compose 寫在 `.env`，Kubernetes 放在名為 `batonlane-settings` 的 secret。`.env` 裡含有 `$` 的值要用單引號包起來。

```sh
BATONLANE_LDAP_URL=ldaps://ldap.example.com
BATONLANE_LDAP_CA_FILE=/certs/company-ca.pem            # 只有私有 CA 才需要，檔案放在 ./certs
BATONLANE_LDAP_BIND_DN=cn=batonlane,ou=services,dc=example,dc=com
BATONLANE_LDAP_BIND_PASSWORD='...'                      # 只有讀取權限的帳號
BATONLANE_LDAP_BASE_DN=ou=people,dc=example,dc=com
```

**Active Directory** 只要多一行，`BIND_DN` 也可以寫成 `batonlane@corp.example.com`：

```sh
BATONLANE_LDAP_TYPE=ad
```

這一行會讓 Batonlane 用 `sAMAccountName` 當帳號、用 `displayName` 當姓名、排除已停用的帳號，並計入巢狀群組（群組裡的群組）。大家可以輸入
`alice`、`CORP\alice` 或 `alice@corp.example.com`。「Domain Users」這類主要群組不會列在 AD 的群組裡，規則請改用 `*`。

其他目錄的群組取自 `memberOf`。沒有 `memberOf` 的話，請設定 `BATONLANE_LDAP_GROUP_BASE_DN`，這時不會展開巢狀群組。帳號、姓名、篩選條件不同時，
可以用 `BATONLANE_LDAP_USER_ATTR`、`BATONLANE_LDAP_NAME_ATTR`、`BATONLANE_LDAP_USER_FILTER` 指定。

**預設情況下，能登入的人都可以在所有 project 工作和核准。** 要限制的話，寫明每個群組能做什麼。規則會累加，`*` 代表所有人，
不符合任何規則的人不能登入：

```sh
BATONLANE_LDAP_ROLES='[{"group": "batonlane-users", "scopes": ["work"], "projects": ["alpha"]},
                  {"group": "batonlane-leads", "scopes": ["approve"], "projects": ["alpha"]}]'
```

| 注意事項 | |
|---|---|
| 加密 | 使用 `ldaps://`，或 `ldap://` 加上 `BATONLANE_LDAP_STARTTLS=1`。一定會檢查憑證 |
| 密碼錯誤 | 5 分鐘內錯 5 次，Batonlane 就不再詢問目錄，避免帳號被鎖 |
| 登入時效 | 12 小時（`BATONLANE_SESSION_HOURS`）。群組異動在下次登入時生效 |
| 已連接的 agent | 90 天（`BATONLANE_AGENT_TOKEN_DAYS`）。**它們不會跟著目錄失效：有人離職時，要撤銷他的名稱**，做法見 [Token](install.md#token) |
| 管理員發的 token | 仍然可用，runner 就是用這種。runner 的名稱不要和真人的帳號相同 |

## Skill 目錄

把大家的 skill 放在同一個 git repo，Batonlane 每分鐘自己拉一次最新內容：

```sh
BATONLANE_CATALOG_GIT=https://git.example.com/ai/skills.git
BATONLANE_CATALOG_GIT_TOKEN='...'       # 只有讀取權限的 token。公開的 repo 不用填
BATONLANE_CATALOG_GIT_REF=main          # 分支或 tag，不填就用預設分支
```

層數不限，每個含有 `SKILL.md` 的資料夾就是一個 skill：

```
skills.git/
  planning/test-planner/SKILL.md      → test-planner，來自 planning
  lab/bench-runner/SKILL.md           → bench-runner，來自 lab
```

- 只支援 `https://`。大多數 git 伺服器用 token 登入時不檢查使用者名稱，需要指定時用 `BATONLANE_CATALOG_GIT_USER`。私有 CA 用
  `SSL_CERT_FILE=/certs/company-ca.pem`。更新頻率用 `BATONLANE_CATALOG_SECONDS` 調整。
- 連不到 repo 時會保留上一次的內容，並在頁面最下方顯示原因。
- 沒有 git 的話，用資料夾也可以：Compose 會掛載 `./catalog`，或 `BATONLANE_CATALOG_PATH` 指定的資料夾；其他環境用 `BATONLANE_CATALOG_DIR`。
  兩者都設定時，以 git 為準。
- 所屬團隊取自 front matter 的 `metadata.owner`，沒有的話用第一層資料夾名稱。
- **skill 找不找得到，取決於 description。** 請用大家平常的說法寫清楚它做什麼、什麼時候用。「Skill 目錄」頁會列出說明太短的 skill。英文說明也能用常見的中文說法找到，反過來也可以。
- 讀不進來的資料夾和重複的名稱，會列在「Skill 目錄」頁的最下方。
- 能登入的人都可以閱讀和安裝裡面的 skill。

**舊版會被發現。** 接手步驟時，如果自己電腦上的 skill 和目錄不同，agent 會提醒。`batonlane skills --update 名稱` 會換成團隊的版本，
原本的保留在 `~/.batonlane/replaced`。只比對 `SKILL.md` 的文字。

個人也可以用 `batonlane skills --publish 名稱` 從自己的電腦發布，或直接貼在網頁上。這種方式只會分享 `SKILL.md`，
所以帶有腳本的 skill 請放進 repo。

## 語言模型

只要提供 OpenAI 相容的 `/chat/completions` 就能用：

```sh
BATONLANE_LLM_URL=https://llm.example.com/v1
BATONLANE_LLM_MODEL=模型名稱
BATONLANE_LLM_API_KEY='...'
```

| 設定 | 用途 |
|---|---|
| `BATONLANE_LLM_FORMAT` | 要求 JSON 的方式：`json_object`（預設）、`json_schema`，兩者都不支援時用 `none` |
| `BATONLANE_LLM_HEADERS` | 額外的 header，JSON 格式，給有自訂驗證的 gateway：`{"X-Api-Key": "..."}` |
| `BATONLANE_LLM_EXTRA` | 加到每個請求裡，例如 `{"temperature": 0.2}` |
| `BATONLANE_LLM_TOOLS` | `auto`（預設）：模型能呼叫工具時，先查資料再發問。`off`：不使用工具 |
| `BATONLANE_LLM_API` | 使用工具時走哪個 API。`auto`（預設）：用 `/v1/chat/completions`，遇到只在 `/v1/responses` 支援工具的 OpenAI 模型就改用後者。`responses`：推理模型在公司 gateway 換了名稱時，自己指定。`chat`：一律用前者 |
| `BATONLANE_LLM_MAX_CALLS` | 每個問題最多呼叫模型幾次，預設 8 |
| `BATONLANE_LLM_TIMEOUT` | 單次呼叫的秒數上限，預設 120。一整個問題最多可能花五倍時間 |
| `BATONLANE_LLM_CONCURRENCY` | 每台 server 同時處理幾個人的問題，預設 16，超過的會排隊，佇列由所有 server 共用 |
| `BATONLANE_LLM_PER_PERSON` | 其中一個人最多佔幾個位置，所有 server 合計，預設 2 |
| `BATONLANE_ALIVE_SECONDS` | server 當掉後，過幾秒由別台接手沒做完的回答，預設 30 |
| `BATONLANE_LLM_MAX_SKILLS` | 一次 prompt 完整介紹幾個 skill，預設 80。超過時挑最相關的，接下來 400 個只給一行簡介，其餘可以搜尋 |
| `SSL_CERT_FILE` | 公司 CA：`/certs/company-ca.pem` |

**模型最好支援 tool calling。** 這樣它會先讀 skill 和現有的工作流，再決定要問什麼。只有 OpenAI 相容的網址不代表支援，
例如 vLLM 要開 `--enable-auto-tool-choice` 和 `--tool-call-parser`。工具不能用時，Batonlane 會自己發現，改成不用工具發問，
十分鐘後再試一次。

**OpenAI 自家的推理模型，例如 `gpt-6.2-sol`，** 只有透過 Responses API 才能使用工具，Batonlane 會從模型名稱判斷。
中間有 gateway 的話，它也要提供 `/v1/responses`。要調整思考程度，請設定
`BATONLANE_LLM_EXTRA='{"reasoning_effort": "low"}'`。

送給模型的有：對話、草稿，以及 skill 的名稱和描述。能用工具時，它還可以讀目錄裡任何 skill 的 `SKILL.md`，以及所有啟用中的
工作流。訪談不會送出 ticket。[協助工作站](agents.md#batonlane-自己的-agent)時則會送出那張
ticket、它的 case，以及 agent 打開的文字附件。草稿的對話只有本人看得到，
建好後就會刪除。

**開放給大家用之前，先檢查模型：**

```sh
docker compose exec server python -m batonlane_server.llm_check --show
```

它會先說明模型能不能呼叫工具，再訪談兩位虛構的員工（由同一個模型扮演），再把得到的工作流和員工實際的做法比對：skill 是否正確、順序、交棒、核准，
以及缺少的 skill。最後顯示是否合格（Good enough），並以 exit code 表示。適合用來比較不同模型，或在每次修改 prompt 後執行。
`--runs 5` 可以看出模型穩不穩定，`--file` 可以換成你自己的員工情境，格式見
[`llm_check.yaml`](../../server/batonlane_server/llm_check.yaml)。

`--hard` 比較難，也更值得參考：六位員工的工作有分路、有退回、有兩個人先後簽核、有三個實驗室同時進行，skill 目錄則是 14 個部門的 127 個虛構 skill，
名稱相似、說明太短、已經淘汰的都有。模型慢的話可能要跑一小時以上。

**目前試過什麼。** 手邊沒有公司的模型，所以兩邊都由 Claude 扮演，而且彼此分開：一個 Claude（Sonnet，另有兩次用較小的 Haiku）在 API 後面當模型，另一個（Sonnet）
當員工，只知道自己的工作，操作真正的網頁。建出來的 11 條工作流放在 [`tests/interviews.yaml`](../../tests/interviews.yaml)，
`tests/test_interviews.py` 會把每一條的每種走法都跑一遍，同時讓其他人試著繞過審核。這證明頁面和規則裝得下這樣的工作，
但不能證明你們的模型會問得好，也不能證明真的同事會怎麼回答。要確認這兩點，請先跑 `--hard`，再找三位同事實際用一次。

## 教訪談者怎麼問

提問的方法寫在訪談指南裡，格式和一般 skill 一樣，是含有 `SKILL.md` 的資料夾。模型平常只看到名稱和描述，需要時才打開全文。
內建的有 `files-and-fields`、`vague-steps`、`hand-over`、`gates-and-rework` 和 `change-a-workflow`，放在
[`guides/`](../../server/batonlane_server/guides/interview)。

不用改程式就能擴充。Compose 會掛載 `./guides`，或 `BATONLANE_GUIDES_PATH` 指定的資料夾；其他環境請自行掛載，
再把 `BATONLANE_GUIDES_DIR` 指向它。

```text
interview/                    # 網頁上的訪談用
  lab-booking/SKILL.md        # 新增：步驟需要實驗室時該問什麼
  hand-over/SKILL.md          # 和內建的同名，所以會取代內建的
workstation/                  # 回答工作站的提問用，見 agents.md
  bench-errors/SKILL.md       # 新增：機台錯誤碼的意思
```

修改後從下一個問題開始生效。指南是給訪談者的指示，所以只應該讓管理者寫入。各部門貢獻的 skill 請放在
[Skill 目錄](#skill-目錄)，對訪談者來說那些是參考資料，不是指示。指南裡的腳本不會執行。

**讓它查設備。** 把 `BATONLANE_EQUIPMENT_FILE` 指向一個列出設備名稱和說明的 YAML 檔，訪談者就能查有哪些設備、要不要預約。沒有設定就沒有這個工具。
用 Compose 時，把檔案放進 `./guides`，再設成 `/guides/equipment.yaml`。格式見
[`examples/equipment.yaml`](../../examples/equipment.yaml)，**裡面的設備是虛構的**。

要改程式、加入自己的必問項目或工具，見[訪談 AI harness 技術文件](harness.md)。

## 沒有模型時怎麼試用和測試

分成三層，只有最後一層需要真的模型：

| 層級 | 由誰回答 | 能確認什麼 |
|---|---|---|
| **1. 完全沒有模型** | 內建的固定問題 | 整個產品流程：登入、目錄、草稿、試跑、審核、交棒 |
| **2. 自動測試** | 一個假的模型 server，照測試的安排回答 | Batonlane 能應付模型的各種狀況：壞掉的 JSON、捏造的 skill、錯誤、逾時、期間的手動修改 |
| **3. `llm_check`** | 公司內部真正的模型 | 這個模型問得好不好、整理出來的工作流對不對 |

第 1 層，附虛構的人員和 skill：

```sh
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

打開 `http://localhost:8080`，用 `alice` / `alice-demo` 或 `bob` / `bob-demo` 登入。固定問題不只用來試用：模型故障時，
使用者按一下就能改用它繼續。

第 2 層包含在 `pytest` 裡。裝了 `slapd` 時，測試會啟動真的 OpenLDAP；裝了 Samba 並以 root 執行時，
也會啟動真的 Active Directory 網域。沒裝就跳過那些項目。

## 訪談的運作方式

```mermaid
sequenceDiagram
  participant P as 使用者
  participant A as Batonlane
  participant M as 模型
  P->>A: 回答
  A->>A: 算出還有哪些事沒決定
  A->>M: 規則、skill、草稿、未決定的事、對話
  loop 還有事情需要查
    M->>A: 讀 skill、搜尋 skill、讀工作流、打開指南
    A-->>M: 內容
  end
  M-->>A: 一個問題、建議的答案，以及小幅修改
  A->>A: 逐項比對目錄和步驟關係
  alt 有修改不合理
    A->>M: 說明哪裡不對（一次）
  end
  A-->>P: 下一個問題，以及更新後的步驟
```

- **還缺什麼由 Batonlane 判斷，不是模型。** 所以比較弱的模型頂多問得生硬，不會漏問某一步由誰做，也不能把半成品說成完成。
- **每條新的工作流都會問每次有什麼不一樣，** 例如 build 編號，之後就是開始時要填的欄位。
- **每條新的工作流都會問到機密資料：** 哪些步驟會碰到，可以存在哪裡。都不會的話，按一下就過。
- **每一題都有建議答案。** 模型沒附上時，會請它補一次。開頭的「想完成什麼」和固定問題模式的「有哪些步驟」只有使用者知道，所以沒有。
- **每次要填的資料、核准點、退回規則、機密資料由使用者確認才算談完。** 模型只能寫下它的理解。核准點、退回和分路是直接從工作流讀出來的，
  所以確認的是實際會發生的事，不是模型的說法。之後又改了這些，或加了步驟，就要重新確認。
- **還有事情沒決定，就不能完成。** 沒有模型時也一樣，全部都能用固定問題或直接在頁面上決定。
- **訪談者只能讀。** 沒有 shell、檔案和網路，也不會執行 skill。skill 在執行工作流時才會用到。頁面會顯示它正在查閱什麼，答完後列出查閱過的東西。
- **模型不會直接寫工作流。** 它只能提出修改。用了不存在的 skill，或讓步驟形成循環，都會被拒絕。
- **每一輪都送出完整狀態。** 不依賴模型的記憶，所以換 server 或換模型都能接著問。
- **回答在背景執行。** 關掉頁面或模型很慢都不會遺失，期間的手動修改也會保留。

程式碼在 [`grill.py`](../../server/batonlane_server/grill.py)（問題、prompt 與檢查）、
[`interviewer.py`](../../server/batonlane_server/interviewer.py)（訪談者的工具）、
[`agent.py`](../../server/batonlane_server/agent.py)（agent 本身，使用
[Pydantic AI](https://github.com/pydantic/pydantic-ai)）、[`llm.py`](../../server/batonlane_server/llm.py)（不用工具時的呼叫）和
[`directory.py`](../../server/batonlane_server/directory.py)（LDAP）。
