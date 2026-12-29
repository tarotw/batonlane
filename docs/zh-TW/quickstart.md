# 第一次使用

[English](../en/quickstart.md) · 下一步：[更多範例](../../examples/README.zh-TW.md)

大約十分鐘，你會在自己的電腦上啟動 Batonlane，並把一件小工作從 Alice 交給 Bob，再交回來。兩個人都由你扮演。
前面先自己打指令，看清楚每一步發生什麼事，最後再交給你的 coding agent 做。

- [1. 啟動 server](#1-啟動-server)
- [2. 連接 Alice 和 Bob](#2-連接-alice-和-bob)
- [3. 加入一條工作流](#3-加入一條工作流)
- [4. Alice 做第一步](#4-alice-做第一步)
- [5. Bob 接手](#5-bob-接手)
- [6. Alice 確認結果](#6-alice-確認結果)
- [7. 換你的 agent 來做](#7-換你的-agent-來做)
- [清除](#清除)
- [遇到問題](#遇到問題)

需要 Docker 和 Compose、Python 3.9 以上、`curl`、`openssl`，以及 bash 或 zsh。

## 1. 啟動 server

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

打開 `http://localhost:8080`，用 `alice` / `alice-demo` 登入。再開一個**無痕視窗**，到同一個網址用 `bob` / `bob-demo` 登入。
這裡的人都是虛構的，也不會用到語言模型。

## 2. 連接 Alice 和 Bob

先安裝 skill，再替兩個人各設一個簡短的指令，這樣一台電腦就能扮演兩個人：

```sh
curl -fsSL http://localhost:8080/install.py | python3 -

alice() { python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py "$@"; }
bob()   { BATONLANE_STATE_DIR=~/.batonlane-bob python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py "$@"; }

alice login --url http://localhost:8080     # 在 Alice 的視窗打開連結並確認
bob   login --url http://localhost:8080     # 在 Bob 的無痕視窗打開連結並確認
```

每個指令會顯示一個連結和一組代碼，確認後出現 `Logged in as alice (scopes: work).`，Bob 也一樣。
`alice` 和 `bob` 這兩個指令只在目前的終端機有效。

## 3. 加入一條工作流

[`first-relay.yaml`](../../examples/workflows/first-relay.yaml) 有兩個步驟：先寫一份短文草稿，再把它改好。改的人不能自己確認，
要由另一個人通過。

```sh
alice workflows --save examples/workflows/first-relay.yaml
```

這時只存成別人看不到的草稿，因為工作流要有同事看過才算數：

1. 在 Alice 的視窗打開「工作流 → first-relay」，在「請誰審核？」填 `bob`，按**送出審核**。
2. 在 Bob 的視窗打開**審核**，看過步驟後按**通過並開放**。

不寫檔案也可以：「首頁 → 建立工作流」會問你平常怎麼做事，再幫你整理成工作流。

## 4. Alice 做第一步

```sh
alice start first-relay topic=coffee
```

她拿到了第一張 ticket：

```
You now hold T-1.

TICKET T-1 [running] Draft a note about coffee
...
STEPS
[>] T-1 draft: Draft a note about coffee (running, alice)
[ ] T-2 improve: Improve the note about coffee (blocked) needs T-1
```

寫好短文、附上檔案，最後留一句話給下一個人：

```sh
echo "Coffee is good. Drink it." > note.md
alice attach note.md
alice done --summary "草稿在 note.md，不確定要寫多長。"
```

如果漏了 `attach`，`done` 會被拒絕，因為這條工作流規定要交出 `note.md`。

## 5. Bob 接手

Bob 完全沒看過前面的過程，他只問接下來做什麼：

```sh
bob next
```

他拿到 T-2，也看到 Alice 留下的內容：

```
[x] T-1 draft: Draft a note about coffee (done, alice)
      草稿在 note.md，不確定要寫多長。
[>] T-2 improve: Improve the note about coffee (running, bob)

FILES
A-1 note.md (from T-1)
```

```sh
bob fetch A-1 -o better.md
echo "Two cups before noon are enough." >> better.md
bob attach better.md --name note.md
bob done --summary "補上建議的份量，其他維持 Alice 的寫法。"
```

結果是 `T-2 is now 'review'`，表示正在等人確認。

## 6. Alice 確認結果

在 Alice 的視窗打開**審核**，新的項目最多要等 15 秒才會出現。她會看到 Bob 的摘要和檔案，可以按**通過**，
也可以寫下意見後退回修改。Bob 那邊不會出現這個項目，因為沒有人能審自己做的東西。

```sh
alice list --cases      # C-1 [done] first-relay coffee (default) {'done': 2}
```

到「執行」點進這一次，可以看到誰在什麼時候做了什麼。

## 7. 換你的 agent 來做

這台電腦上的 Claude Code 和 OpenCode 用的就是 Alice 的連線。開一個**新的**對話，跟它說：

> 用 Batonlane 開始 first-relay 這條工作流，主題是茶。

agent 會執行同樣的指令，寫好短文並留下交接。接著輸入 `bob next`，就能看到它留給 Bob 什麼。
**Codex** 請先看[它的設定](agents.md#codex)：它預設擋網路，也連不到 `localhost`。

**接下來可以看**

- [更多範例](../../examples/README.zh-TW.md)：退回重做、同時進行的步驟、核准、用程式當 worker
- [建立工作流](builder.md)：網頁上的訪談，以及團隊的 skill
- [安裝 server](install.md)：給多台電腦使用的正式 server

## 清除

**這會刪除整個試用環境和裡面的所有資料。** 請在 `batonlane` 資料夾裡執行：

```sh
docker compose -f compose.yaml -f compose.demo.yaml down -v
rm -r ~/.batonlane-bob note.md better.md
```

如果也要移除 skill 和 Alice 的登入資料，請刪除 `~/.agents/skills/batonlane-tickets`、`~/.claude/skills/batonlane-tickets`
和 `~/.batonlane`。如果你還有連到其他 Batonlane server，請保留。

## 遇到問題

| 你看到 | 怎麼處理 |
|---|---|
| `set it in .env` | 在 `batonlane` 資料夾裡執行第 1 步的 `printf` 那一行 |
| `port is already allocated` | 有其他程式占用 8080 port。關掉它再啟動一次 |
| server 的 log 出現 `password authentication failed` | 第一次啟動後又重新產生了 `.env`。試用環境直接清除再重來即可 |
| `Not confirmed yet` | 先在瀏覽器確認代碼，再執行一次同樣的 `login` 指令 |
| 應該是 Bob，卻出現 `Logged in as alice` | 連結開在 Alice 的視窗了。重新執行 `bob login`，改用無痕視窗打開 |
| `no active workflow 'first-relay'` | 照第 3 步，由 Bob 通過這條工作流 |
| `Nothing to do right now` | 前一步還沒完成，或正在等人處理。到「執行」查看 |
| 其他狀況 | 看 `docker compose logs server`，也歡迎[開 issue](https://github.com/tarotw/batonlane/issues) |
