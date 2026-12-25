# 在網頁上建立工作流

[English](../en/builder.md) · 相關：[安裝](install.md)、[連接 agent](agents.md)

使用者說明自己怎麼做事，Batonworks 追問缺少的部分並對應 skill，最後得到一條任何人都能在自己的 agent 裡開始、交棒的工作流。

- [使用者怎麼用](#使用者怎麼用)
- [用 LDAP 登入](#用-ldap-登入)
- [Skill 目錄](#skill-目錄)
- [語言模型](#語言模型)
- [沒有模型時怎麼試用和測試](#沒有模型時怎麼試用和測試)
- [訪談的運作方式](#訪談的運作方式)

## 使用者怎麼用

1. 用公司帳號**登入**。
2. **我的 agent**：安裝 skill 並連接 agent，每台電腦做一次。指令會顯示一組代碼，在網頁上確認即可，不用複製 token。
   agent 會用你的名義工作，但永遠不能核准。
3. **工作流 → 建立工作流**：回答問題。步驟會出現在對話旁邊，所有內容也能直接手動修改。「還沒決定」清單就是 Batonworks 接下來要問的事。
4. **發布**，然後**開始**。把頁面上的那句話告訴你的 agent，例如「用 Batonworks 接手 T-12」。
5. 步驟完成後，下一個人會在「待我處理 → 輪到你的步驟」看到它，以及要告訴自己 agent 的那句話。

工作流的每個步驟現在會記錄：

| 檔案裡的欄位 | 意思 |
|---|---|
| `skill` | agent 要用的 skill。同事如果沒有，用 `batonworks skills --install 名稱` 安裝 |
| `by: person` | 由人動手做。agent 會告訴使用者要做什麼，並記下結果。runner 會跳過 |
| `gap` | 缺少的 skill。所有缺口都列在「Skill 目錄」頁 |
| `assignee` | 帳號、`@starter`（啟動案件的人）或 `@anyone`（誰有空誰做） |
| `deliver` | 要留給下一個人的東西 |
| `outputs` | 必須附上的檔案或連結，沒附上就不能完成這一步 |
| `reviewer` | 由誰核准或審查：帳號，或 `@other`（執行者以外的人） |

**工作流會越用越好。** 執行的人可以把遇到的阻礙告訴 agent，建議會出現在工作流頁面上。按「修改」時，Batonworks 會從這些建議開始對話，
處理完再按「已處理」。

發布自己的工作流不需要 `approve` 權限，修改別人的才需要。

## 用 LDAP 登入

Compose 寫在 `.env`，Kubernetes 放在名為 `batonworks-settings` 的 secret。`.env` 裡含有 `$` 的值要用單引號包起來。

```sh
BATONWORKS_LDAP_URL=ldaps://ldap.example.com
BATONWORKS_LDAP_CA_FILE=/certs/company-ca.pem            # 只有私有 CA 才需要，檔案放在 ./certs
BATONWORKS_LDAP_BIND_DN=cn=batonworks,ou=services,dc=example,dc=com
BATONWORKS_LDAP_BIND_PASSWORD='...'                      # 只有讀取權限的帳號
BATONWORKS_LDAP_BASE_DN=ou=people,dc=example,dc=com
```

**Active Directory** 只要多一行，`BIND_DN` 也可以寫成 `batonworks@corp.example.com`：

```sh
BATONWORKS_LDAP_TYPE=ad
```

這一行會讓 Batonworks 用 `sAMAccountName` 當帳號、用 `displayName` 當姓名、排除已停用的帳號，並計入巢狀群組（群組裡的群組）。大家可以輸入
`alice`、`CORP\alice` 或 `alice@corp.example.com`。「Domain Users」這類主要群組不會列在 AD 的群組裡，規則請改用 `*`。

其他目錄的群組取自 `memberOf`。沒有 `memberOf` 的話，請設定 `BATONWORKS_LDAP_GROUP_BASE_DN`，這時不會展開巢狀群組。帳號、姓名、篩選條件不同時，
可以用 `BATONWORKS_LDAP_USER_ATTR`、`BATONWORKS_LDAP_NAME_ATTR`、`BATONWORKS_LDAP_USER_FILTER` 指定。

**預設情況下，能登入的人都可以在所有 project 工作和核准。** 要限制的話，寫明每個群組能做什麼。規則會累加，`*` 代表所有人，
不符合任何規則的人不能登入：

```sh
BATONWORKS_LDAP_ROLES='[{"group": "batonworks-users", "scopes": ["work"], "projects": ["alpha"]},
                  {"group": "batonworks-leads", "scopes": ["approve"], "projects": ["alpha"]}]'
```

| 注意事項 | |
|---|---|
| 加密 | 使用 `ldaps://`，或 `ldap://` 加上 `BATONWORKS_LDAP_STARTTLS=1`。一定會檢查憑證 |
| 密碼錯誤 | 5 分鐘內錯 5 次，Batonworks 就不再詢問目錄，避免帳號被鎖 |
| 登入時效 | 12 小時（`BATONWORKS_SESSION_HOURS`）。群組異動在下次登入時生效 |
| 已連接的 agent | 90 天（`BATONWORKS_AGENT_TOKEN_DAYS`）。**它們不會跟著目錄失效：有人離職時，要撤銷他的名稱**，做法見 [Token](install.md#token) |
| 管理員發的 token | 仍然可用，runner 就是用這種。runner 的名稱不要和真人的帳號相同 |

## Skill 目錄

把大家的 skill 放在同一個 git repo，Batonworks 每分鐘自己拉一次最新內容：

```sh
BATONWORKS_CATALOG_GIT=https://git.example.com/ai/skills.git
BATONWORKS_CATALOG_GIT_TOKEN='...'       # 只有讀取權限的 token。公開的 repo 不用填
BATONWORKS_CATALOG_GIT_REF=main          # 分支或 tag，不填就用預設分支
```

層數不限，每個含有 `SKILL.md` 的資料夾就是一個 skill：

```
skills.git/
  planning/test-planner/SKILL.md      → test-planner，來自 planning
  lab/bench-runner/SKILL.md           → bench-runner，來自 lab
```

- 只支援 `https://`。大多數 git 伺服器用 token 登入時不檢查使用者名稱，需要指定時用 `BATONWORKS_CATALOG_GIT_USER`。私有 CA 用
  `SSL_CERT_FILE=/certs/company-ca.pem`。更新頻率用 `BATONWORKS_CATALOG_SECONDS` 調整。
- 連不到 repo 時會保留上一次的內容，並在頁面最下方顯示原因。
- 沒有 git 的話，用資料夾也可以：Compose 會掛載 `./catalog`，或 `BATONWORKS_CATALOG_PATH` 指定的資料夾；其他環境用 `BATONWORKS_CATALOG_DIR`。
  兩者都設定時，以 git 為準。
- 所屬團隊取自 front matter 的 `metadata.owner`，沒有的話用第一層資料夾名稱。
- **skill 找不找得到，取決於 description。** 請用大家平常的說法寫清楚它做什麼、什麼時候用。
- 讀不進來的資料夾和重複的名稱，會列在「Skill 目錄」頁的最下方。
- 能登入的人都可以閱讀和安裝裡面的 skill。

**舊版會被發現。** 接手步驟時，如果自己電腦上的 skill 和目錄不同，agent 會提醒。`batonworks skills --update 名稱` 會換成團隊的版本，
原本的保留在 `~/.batonworks/replaced`。只比對 `SKILL.md` 的文字。

個人也可以用 `batonworks skills --publish 名稱` 從自己的電腦發布，或直接貼在網頁上。這種方式只會分享 `SKILL.md`，
所以帶有腳本的 skill 請放進 repo。

## 語言模型

只要提供 OpenAI 相容的 `/chat/completions` 就能用：

```sh
BATONWORKS_LLM_URL=https://llm.example.com/v1
BATONWORKS_LLM_MODEL=模型名稱
BATONWORKS_LLM_API_KEY='...'
```

| 設定 | 用途 |
|---|---|
| `BATONWORKS_LLM_FORMAT` | 要求 JSON 的方式：`json_object`（預設）、`json_schema`，兩者都不支援時用 `none` |
| `BATONWORKS_LLM_HEADERS` | 額外的 header，JSON 格式，給有自訂驗證的 gateway：`{"X-Api-Key": "..."}` |
| `BATONWORKS_LLM_EXTRA` | 加到每個請求裡，例如 `{"temperature": 0.2}` |
| `BATONWORKS_LLM_TIMEOUT` | 單次回答的秒數上限，預設 120 |
| `BATONWORKS_LLM_CONCURRENCY` | 每台 server 同時處理的回答數，預設 4 |
| `BATONWORKS_LLM_MAX_SKILLS` | 一次 prompt 介紹幾個 skill，預設 80。超過時挑最相關的 |
| `SSL_CERT_FILE` | 公司 CA：`/certs/company-ca.pem` |

送給模型的有：對話、草稿，以及 skill 的名稱和描述。不會送出 ticket、檔案或 skill 的內文。草稿的對話只有本人看得到，
發布後就會刪除。

**開放給大家用之前，先檢查模型：**

```sh
docker compose exec server python -m batonworks_server.llm_check --show
```

它會訪談兩位虛構的員工（由同一個模型扮演），再把得到的工作流和員工實際的做法比對：skill 是否正確、順序、交棒、核准，
以及缺少的 skill。最後顯示是否合格（Good enough），並以 exit code 表示。適合用來比較不同模型，或在每次修改 prompt 後執行。
`--runs 5` 可以看出模型穩不穩定，`--file` 可以換成你自己的員工情境，格式見
[`llm_check.yaml`](../../server/batonworks_server/llm_check.yaml)。

## 沒有模型時怎麼試用和測試

分成三層，只有最後一層需要真的模型：

| 層級 | 由誰回答 | 能確認什麼 |
|---|---|---|
| **1. 完全沒有模型** | 內建的固定問題 | 整個產品流程：登入、目錄、草稿、發布、交棒 |
| **2. 自動測試** | 一個假的模型 server，照測試的安排回答 | Batonworks 能應付模型的各種狀況：壞掉的 JSON、捏造的 skill、錯誤、逾時、期間的手動修改 |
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
  participant A as Batonworks
  participant M as 模型
  P->>A: 回答
  A->>A: 算出還有哪些事沒決定
  A->>M: 規則、skill、草稿、未決定的事、對話
  M-->>A: 一個問題、選項，以及小幅修改
  A->>A: 逐項比對目錄和步驟關係
  alt 有修改不合理
    A->>M: 說明哪裡不對（一次）
  end
  A-->>P: 下一個問題，以及更新後的步驟
```

- **還缺什麼由 Batonworks 判斷，不是模型。** 所以比較弱的模型頂多問得生硬，不會漏問某一步由誰做，也不能把半成品說成完成。
- **模型不會直接寫工作流。** 它只能提出修改。用了不存在的 skill，或讓步驟形成循環，都會被拒絕。
- **每一輪都送出完整狀態。** 不依賴模型的記憶，所以換 server 或換模型都能接著問。
- **回答在背景執行。** 關掉頁面或模型很慢都不會遺失，期間的手動修改也會保留。

程式碼在 [`grill.py`](../../server/batonworks_server/grill.py)（問題、prompt 與檢查）、
[`llm.py`](../../server/batonworks_server/llm.py)（唯一的一次 HTTP 呼叫）和
[`directory.py`](../../server/batonworks_server/directory.py)（LDAP）。
