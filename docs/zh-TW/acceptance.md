# 驗證紀錄

[English](../en/acceptance.md) · 最後更新 2026-12-30。P0 到 P4 是 2026-12-23 用 0.1 版在 Linux arm64 上檢查的。

| 階段 | 檢查 | 結果 |
|---|---|---|
| **P0** | lint、PostgreSQL 15 與 17 的測試、兩個映像、manifest | 本機全部通過 |
| **P1** | 真實的 Claude Code、Codex、OpenCode 接力一次 | 通過，限制見下方 |
| **P1** | 該用 skill 時有沒有用 | 60 次中 58 次；不該用的 30 次中 0 次誤用 |
| **P2** | 不用指令完成核准、退回、回答、重試 | 自動化瀏覽器測試通過。還沒有外部人員試用 |
| **P3** | 無人值守 runner | 映像可建置，`command` 模式完成了一張 ticket。**沒有搭配真實模型跑過** |
| **P4** | Kubernetes | manifest 格式正確，**從未部署**。備份與還原在 Docker 上試過 |
| **P5** | LDAP 登入、會到期的 token | 用真的 OpenLDAP，以及由 Samba 提供的 Active Directory 網域測試通過，包含 TLS。**還沒試過微軟自己的伺服器** |
| **P5** | 保存期限 | 還沒開始 |
| **P6** | 在網頁建立工作流、開始、交棒 | 自動化瀏覽器測試通過，包含固定問題和假模型兩種方式 |
| **P6** | 用真的模型訪談 | [由 Claude 分別扮演](builder.md#語言模型)模型和員工，在真正的頁面上建出 11 條工作流。**還沒用公司的模型或真人試過。** 請在內網執行 `llm_check --hard` |
| **P6** | 必交成果、審核人、提醒、選項、skill 版本、改善建議 | 自動測試通過，**還沒用真的 agent 和真的聊天 webhook 試過** |
| **P6** | 檔案與其他欄位 | 自動測試通過，包含真的瀏覽器、指令、假模型，以及從前一版的資料表升級。**還沒用真的模型、OpenCode 對話或公司系統試過** |
| **P6** | [從 OpenCode 執行的引導](opencode.md)：網頁、`guide`、`/batonlane`、放行規則 | 自動測試通過，包含真的瀏覽器。安裝、登入、`/batonlane`、開始到完成第一步在 OpenCode 1.19.6 上走過一次，模型的回答是事先寫好的；2.7.0 只看過選單。**Windows 的指令沒有試過，也還沒用真的模型試過** |
| **P6** | 工作流的封存、還原與刪除 | 自動測試通過，包含真的瀏覽器、指令、排程，以及從 main 前一版的 server 升級 |
| **P6** | 含 LDAP 的 Compose，以及 server 映像 | 已建置並啟動，由程式輸入指令、點擊按鈕，把[第一次使用](quickstart.md)和四個[範例](../../examples/README.zh-TW.md)從頭跑到尾。**base image 並不完全相同：** 當時連不到 Debian 的套件伺服器，所以 server 改用 `python:3.12` 並略過 `apt-get` 那一行，試用帳號目錄改用 Ubuntu 24.04 |
| **P6** | 0.3 版的 runner 映像 | 已建置，搭配 OpenCode 1.19.6 在容器裡連續完成五張 ticket。模型的回答是事先寫好的，base image 用 `node:22`。過程中發現並修正：OpenCode 1.x 會把檔案寫到 `$PWD`，不是 ticket 的資料夾 |
| **P6** | 0.3 版的 skill 搭配 OpenCode，走 `/v1/responses` | [接力檢查](handover.md#b-從-opencode-透過-skill-接力系統的原意)含核准、退回、分路和審核，1.19.6 和 2.7.0 各一次，都是 13 / 13。模型由 Claude（Sonnet）扮演。**還沒用真的 GPT-6.2 Sol 試過** |
| **P6** | [移入公司內部](handover.md)的安裝步驟 | git bundle、映像打包和載入、啟動、登入，照文件走過一次。base image 用替代的，沒有真的在封閉網路裡做 |

## P1：接力

| 步驟 | 人與工具 | 經過 |
|---|---|---|
| T-1 | Alice，Claude Code 2.1.354 | 問「接下來做什麼」，領到 ticket，寫好並附上 `plan.md`，留下交接後完成 |
| T-2 | Bob，Codex 0.180.0 | 領下一步，讀了 Alice 的計畫，發現漏了一項，退回 |
| T-3 | Carol，OpenCode 1.19.6 | 領到 T-1 的複本，連同舊計畫和 Bob 的理由，補上後完成 |

歷史紀錄裡，每一步的人和工具都正確。三人之間沒有透過 Batonlane 以外的管道傳遞資訊。

限制：

- 三個人都由同一位操作者扮演，在同一台機器上，用非互動模式執行。還沒有三位同事真的試過。
- 計畫必須包含哪一項，是 Bob 的使用者告訴他的。
- 測試機上 Codex 的 sandbox 起不來（Ubuntu 限制 user namespace），所以接力時它的指令是在 sandbox 外執行。sandbox 設定另外在容器裡
  驗證過：連得到 Batonlane，連不到其他網站，也寫不到專案以外的地方。
- skill 裝在專案資料夾。裝在家目錄的部分只驗證了檔案，還沒有用 Claude Code 實際試過。

## P1：agent 會不會想到用這個 skill

這是 skill 還用另一個名字時量到的。Codex 只看得到 skill 的名稱，所以現在的結果可能不同。

20 句應該用到 skill 的話，加上 10 句不該用的，中英文都有，每個工具各跑一次。句子在
[trigger-prompts.json](../trigger-prompts.json)。

| 工具與模型 | 該用：用了 | 不該用：用了 |
|---|---|---|
| Claude Code，Opus 5.5 | 19 / 20 | 0 / 10 |
| Codex，GPT-6.3 Astra，low effort | 20 / 20 | 0 / 10 |
| OpenCode，DeepSeek V4.1 Flash | 19 / 20 | 0 / 10 |

漏掉的兩句是「前一步的計畫漏了一項，退回去重做」和「這張票要等測試跑完，兩小時後再看」，當時都沒有前面的對話。
每句只試了一次，所以工具之間的小差距沒有意義。

## 完全沒測過的

Windows、macOS、公司的代理或憑證、大量使用者同時使用、長期運轉。
