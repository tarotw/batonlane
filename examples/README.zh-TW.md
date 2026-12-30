# 範例

[English](README.md) · 第一次使用請先看[第一次使用](../docs/zh-TW/quickstart.md)，下面用到的 `alice` 和 `bob` 指令也在那裡設定。

| 工作流 | 示範什麼 | 步驟 |
|---|---|---|
| [first-relay](workflows/first-relay.yaml) | 帶著檔案交接，並由另一個人確認 | draft → improve |
| [bug-fix](workflows/bug-fix.yaml) | 附上原因，退回前面的步驟 | reproduce → fix → check |
| [release](workflows/release.yaml) | 同時進行的步驟、有按鈕的提問、核准、由人動手的步驟 | notes + tests + docs → publish |
| [disk-report](workflows/disk-report.yaml) | 用一支程式當無人值守的 worker，不需要 AI | measure → judge |
| [spec-check](workflows/spec-check.yaml) | 開始時上傳檔案、選地點，做到某一步再交 log 和數字 | limits → measure → judge |
| [regression](workflows/regression.yaml) | 較長的測試流程，需要有特定能力的 worker | plan → cases → run → report |
| [build-check](workflows/build-check.yaml) | 每一步都能[在網頁上執行](../docs/zh-TW/web-steps.md)，搭配三個虛構的系統。需要語言模型 | run → triage → report |

[`skills/`](skills) 是虛構的團隊 skill，也就是試用環境「Skill 目錄」頁面上看到的那些。
[`connections.yaml`](connections.yaml) 和 [`made_up_systems.py`](made_up_systems.py) 是 demo 裡供網頁步驟使用的虛構系統。
[`equipment.yaml`](equipment.yaml) 是虛構的設備清單，示範[讓訪談者查設備](../docs/zh-TW/builder.md#教訪談者怎麼問)的檔案格式。
[`pydantic_ai_steps.py`](pydantic_ai_steps.py) 用七個小步驟介紹 Batonlane 的 agent 所用的套件，不需要模型，說明在[技術文件](../docs/zh-TW/harness.md#8-pydantic-ai從零開始到我們的-agent)。

## 怎麼使用

```sh
alice workflows --save examples/workflows/bug-fix.yaml
```

接著到網頁的「工作流 → bug-fix」送出審核給 Bob，再到他的視窗的「審核」頁通過。之後可以自己打指令，也可以直接跟 agent 說。
想做自己的工作流，就複製一個檔案、改掉 `name` 再儲存。所有欄位的說明在[建立工作流](../docs/zh-TW/builder.md)。

## bug-fix：退回重做

| 誰 | 輸入 | 或跟 agent 說 |
|---|---|---|
| Alice | `alice start bug-fix issue="匯出是空的"` | 「用 Batonlane 開始 bug-fix，問題是匯出是空的」 |
| Alice | 完成 *reproduce*，用 `alice next` 拿下一步，再完成 *fix* | 「做完後繼續下一步」 |
| Bob | `bob next`，然後 `bob rework T-4 "只有一筆資料時還是空的"` | 「只有一筆時還是會壞，退回修正那一步」 |
| Alice | `alice next` | 「接下來做什麼？」 |

請把 `T-4` 換成你自己的 *fix* ticket 編號。Alice 會拿到這一步的新副本，裡面有 Bob 的原因和她之前的版本，
舊的 ticket 則留在歷史紀錄裡。`fix` 需要一個叫做 `change` 的連結：
`alice attach --uri https://example.com/pull/7 --name change`。

## release：同時進行，並經過核准

1. `alice start release version=1.4` 讓 Alice 拿到 release notes，同時 `bob next` 讓 Bob 拿到測試。
2. 有一個測試失敗，Bob 不想自己決定。下面的選項會變成「審核」裡的按鈕：

   ```sh
   bob ask "有一個測試失敗，怎麼辦？" --option "先修好" --option "照樣發布"
   ```

3. 有人回答後，`bob next` 會再給他同一張 ticket，裡面附上答案。
4. 三個步驟都完成後，*Publish* 會出現在「審核」。在有人按下**核准**之前，誰都拿不到這一步，agent 也不能核准。
5. *Publish* 標了 `by: person`。拿到它的 agent 會告訴你要做什麼，再把你回報的結果記下來。

## disk-report：用程式當 worker

不是每一步都需要 agent。runner 會領取它的程式做得來的 ticket。先儲存這條工作流，由 Bob 通過，然後：

```sh
alice start disk-report       # 會說第一步現在不是你的，因為它需要宣告 `script` 的 worker
```

替 runner 建立自己的 token，並在 `batonlane` 資料夾裡啟動：

```sh
. ./.env
TOKEN=$(curl -fsS -X POST http://localhost:8080/v1/tokens -H "Authorization: Bearer $BATONLANE_ADMIN_TOKEN" \
  -H 'Content-Type: application/json' -d '{"principal": "script-runner", "scopes": ["work"], "projects": ["default"]}' \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["token"])')

BATONLANE_URL=http://localhost:8080 BATONLANE_TOKEN=$TOKEN BATONLANE_AGENT=command BATONLANE_CAPABILITIES=script \
  BATONLANE_WORKDIR=/tmp/batonlane-work BATONLANE_COMMAND="sh $PWD/examples/unattended/disk-report.sh" python3 runner/batonlane_runner.py
```

它會馬上領走等待中的 ticket，然後繼續等下一張。用 Ctrl+C 停止後，
`alice next` 就會把量到的數字交給 Alice。

整個 worker 就是 [`disk-report.sh`](unattended/disk-report.sh)：做一件事、用 `attach` 附上結果、以 `done` 或 `fail` 結束。
把 `df -h` 換成你自己的程式即可。自己寫的程式可以像這樣直接在電腦上跑；會啟動 *agent* 的 runner
則應該[放在容器裡](../docs/zh-TW/agents.md#6-無人值守的-worker)。

## 測過什麼

除了 `regression` 和 `spec-check`，這裡的工作流都在 Docker 試用環境裡從頭到尾跑過，由程式輸入指令並點擊按鈕。
跟 agent 說的那些句子，還沒有用真正的 agent 試過。
