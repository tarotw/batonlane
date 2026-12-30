# 從 OpenCode 執行工作流

[English](../en/opencode.md) · 相關：[在網頁上執行步驟](web-steps.md)、[接上 agent](agents.md)

給每天要用的人看。同樣的內容在 Batonlane 網頁的「從自己的 agent 執行」也有，而且指令已經填好你們 server 的網址。

**什麼時候要從 OpenCode 執行？** 步驟的 skill 會執行 script，或需要你電腦上的檔案和工具時。其他情況也可以[直接在網頁做](web-steps.md)，
不用安裝任何東西。同一件工作可以在兩邊換手。

## 設定一次

1. **安裝 skill。** 在自己電腦的終端機執行，需要 Python 3.9 以上：

   ```sh
   curl -fsSL https://batonlane.example.com/install.py | python3 -
   ```

   Windows 用 PowerShell（還沒有人在 Windows 上試過）：

   ```powershell
   irm https://batonlane.example.com/install.py -OutFile install.py; python install.py
   ```

2. **連接帳號。** 指令會顯示連結和代碼，打開連結、核對代碼、按確認：

   ```sh
   python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py login --url https://batonlane.example.com
   ```

3. **開一個新的 OpenCode 對話**，輸入 `/batonlane`。它會列出輪到你的事、可以開始的工作流，以及你可以怎麼說。
   一定要是新的對話，因為 skill 和指令是啟動時讀取的。

第 2 步也可以省略：直接輸入 `/batonlane`，agent 會自己開始登入，把連結和代碼給你。

## 走完一條工作流

在放工作檔案的資料夾裡打開 OpenCode。

| | 你做什麼 | agent 做什麼 |
|---|---|---|
| 1. 開始 | 「用 Batonlane 開始工作流 spec-check，build：B7，spec：./B7-spec.pdf」 | 上傳檔案、領走第一步。缺少的資料會問你 |
| 2. 執行 | 回答問題，看它做 | 讀前面的交接，使用這一步指定的 skill，附上成果 |
| 3. 完成 | 「做完了，先給我看交接內容」 | 寫好交接，你同意後結束這一步，並說出**接下來輪到誰** |
| 4. 換人 | 輪到你就說「繼續」。輪到同事，你就完成了 | 領走下一步，或告訴你在等誰 |
| 5. 審核 | 審核人到網頁的「審核」按通過或退回 | agent 不能核准，只會給你連結 |

不用背這句話：在網頁打開那條工作流，展開**從 OpenCode 或其他自己的 agent 執行**，填好的內容會變成一句可以複製的話。
同事交給你的步驟，在「首頁」也有對應的一句話，或直接問「接下來做什麼？」。

執行過程中常用的說法：

| 你想做的事 | 跟 agent 說 |
|---|---|
| 給它一個檔案 | 「log 在 ./logs/run1.txt」 |
| 卡住了 | 「問問 Batonlane 這個錯誤怎麼處理」 |
| 要別人決定 | 「問主管要測哪一個版本」 |
| 交給同事 | 「把這一步交給 bob」 |
| 要等好幾個小時 | 「兩小時後再來看結果」 |
| 前面的步驟有錯 | 「計畫漏了一項，退回去重做」 |
| 對話關掉了 | 開新的對話，說「繼續 T-12」 |

**換到網頁：** 在那一步按「移到這裡執行」。**從網頁換回來：** 跟 agent 說「接手 T-12」。檔案和紀錄都會跟著走，對話不會。

## 遇到問題

| 看到的狀況 | 怎麼處理 |
|---|---|
| 輸入 `/` 找不到 `batonlane` | 重跑第 1 步，再開新的對話。安裝程式會說指令檔放在哪裡。如果你自己已經有同名的指令，它不會覆蓋 |
| `not logged in` | 重做第 2 步。連線 90 天到期 |
| agent 沒有用 Batonlane | 開新的對話，說「用 batonlane-tickets skill」 |
| `Nothing to do right now` | 前面的步驟還沒完成，或在等人處理。到網頁的「執行」看是哪一步 |
| `you no longer hold T-12` | 這一步已經在別人手上，或你在別處接手了 |
| 每個指令都要你確認 | 你的設定裡 `permission.bash` 是 `ask`。照下面放行這一支程式 |

```json
{"permission": {"bash": {
  "*": "ask",
  "python3 *batonlane-tickets/scripts/batonlane.py *": "allow"
}}}
```

OpenCode 1.x 以最後一條符合的規則為準，所以 `*` 要放前面。

**試過什麼：** 安裝、`/batonlane`、開始工作流、附檔、完成，以及上面的權限設定，都在 OpenCode 1.19.6 上走過，但模型的回答是事先寫好的。
2.7.0 只確認選單裡看得到 `/batonlane`。真的模型會不會照著帶使用者，還要在公司內試。
