# 安裝 server

[English](../en/install.md) · 下一步：[接上 agent](agents.md) · 要帶進封閉的公司網路，請看[移入公司內部](handover.md)

Batonlane 由一個無狀態的 server 和一個 PostgreSQL 資料庫組成。agent 和人都用 HTTP 連進來，server 不會主動連到任何人的電腦。

- [需要準備什麼](#需要準備什麼)
- [方式 A：用 Docker 裝在一台機器上](#方式-a用-docker-裝在一台機器上)
- [方式 B：Kubernetes](#方式-bkubernetes)
- [Token](#token)
- [共用設備、workflow 與排程](#共用設備workflow-與排程)
- [通知](#通知)
- [備份、還原與升級](#備份還原與升級)
- [遇到問題](#遇到問題)

## 需要準備什麼

| 用途 | 需求 |
|---|---|
| server | Docker 和 Compose，或一個 Kubernetes cluster |
| 資料庫 | PostgreSQL 15 以上。用 Compose 的話已經包含 |
| 每個人的電腦 | Python 3.9 以上，並且連得到 server |
| 全體 | server 的一個 DNS 名稱（例如 `batonlane.example.com`），使用 HTTPS |

一開始就用 DNS 名稱，不要用 `localhost` 或 IP。Codex 的 sandbox 可以放行指定的名稱，但這兩種寫法會被擋。

## 方式 A：用 Docker 裝在一台機器上

**1. 取得程式並產生密碼。** `.env` 不會進 git。

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\nBATONLANE_PUBLIC_URL=https://batonlane.example.com\n' \
  "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
chmod 600 .env
```

**2. 啟動，並確認有回應。**

```sh
docker compose up -d --build --wait
curl -fsS http://127.0.0.1:8080/readyz      # {"ok":true}
```

第一次啟動時會自動建立資料表。

**3. 在前面加上 HTTPS。** Compose 只把 server 開在 `127.0.0.1:8080`，要加上反向代理，其他電腦才連得到。以同一台機器上的
[Caddy](https://caddyserver.com) 為例：

```
batonlane.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

這個名稱如果從網際網路連得到，Caddy 會自動取得公開憑證。在內網請使用公司的憑證（`tls cert.pem key.pem`）。
代理要讓 30 MB 的上傳通過（nginx 預設只收 1 MB，要設定 `client_max_body_size 30m;`，Caddy 不用改）。單一檔案的上限是
`BATONLANE_MAX_FILE_MB`，預設 25。

`/metrics`、`/install.py`、`/skill.tar.gz` 這三個路徑不需登入，所以 server 要放在內網，或在代理擋住它們。

**4. 打開 `https://batonlane.example.com`。** 會看到登入頁。登入用的 token 請照[下面](#token)建立。

只在一台機器上試用時，可以不設代理，直接用 `http://127.0.0.1:8080`。Codex 例外，它一定要用名稱。

## 方式 B：Kubernetes

[`deploy/k8s/batonlane.yaml`](../../deploy/k8s/batonlane.yaml) 包含兩份 server、一個 Service、一個 Ingress 和一個 runner。
它通過了格式檢查，但**還沒有在真實的 cluster 上跑過**。

**1. 建立映像，推到你的 registry。**

```sh
docker build -f deploy/docker/server.Dockerfile -t registry.example.com/batonlane-server:0.3.0 .
docker build -f deploy/docker/runner.Dockerfile --build-arg AGENT_PACKAGE=@openai/codex \
  -t registry.example.com/batonlane-runner-codex:0.3.0 .
docker push registry.example.com/batonlane-server:0.3.0
docker push registry.example.com/batonlane-runner-codex:0.3.0
```

**2. 準備 PostgreSQL 15 以上。** 使用既有的資料庫服務或 operator，這份 manifest 不包含資料庫。

**3. 建立 secret。** `RUNNER_TOKEN` 要等 server 跑起來才能發，先放一個佔位的值。

```sh
kubectl create namespace batonlane
kubectl -n batonlane create secret generic batonlane \
  --from-literal=DATABASE_URL='postgresql://batonlane:PASSWORD@db.example.com:5432/batonlane' \
  --from-literal=ADMIN_TOKEN="$(openssl rand -hex 32)" \
  --from-literal=RUNNER_TOKEN=placeholder
```

runner 還會讀一個叫 `batonlane-model-credentials` 的 secret，裡面放 agent 連接模型需要的變數，例如 `OPENAI_API_KEY`。

**4. 修改 manifest：** 兩個映像的名稱，以及 `BATONLANE_PUBLIC_URL` 和 Ingress 裡的 `batonlane.example.com`。不需要無人值守的話，
就把 runner 那個 Deployment 刪掉。

**5. 套用。**

```sh
kubectl -n batonlane apply -f deploy/k8s/batonlane.yaml
kubectl -n batonlane rollout status deployment/batonlane-server
```

**6. 給每個 runner 各自的 token**（見下一節），放進 `RUNNER_TOKEN`，再重新啟動 runner。

多份 server 不需要選 leader，它們透過資料庫協調。請另外加上 NetworkPolicy，讓 runner 只連得到 Batonlane、模型端點和必要的內部服務。

## Token

`.env` 裡的 admin token 只用來發其他 token，平常不要用它工作。

| scope | 可以做什麼 | 給誰 |
|---|---|---|
| `work` | 建立 case、領 ticket、完成 ticket、儲存 workflow 草稿 | 每個人的 agent，以及 runner |
| `approve` | 核准、退回、回答、重試、跳過、取消、通過 workflow、設定排程 | 人，用在 dashboard |
| `admin` | 全部，包括 token 和設備 | 管理員 |

**`approve` token 不要放在執行 agent 的電腦上。** agent 會用那台電腦上的 token 工作。如果同一個 token 能核准，
agent 就能核准自己的成果。

```sh
. ./.env; BATONLANE=http://127.0.0.1:8080
new_token() {   # 名稱、scope、project
  curl -fsS -X POST $BATONLANE/v1/tokens -H "Authorization: Bearer $BATONLANE_ADMIN_TOKEN" \
    -H 'Content-Type: application/json' -d "{\"principal\": \"$1\", \"scopes\": $2, \"projects\": $3}"; echo
}
new_token alice       '["work"]'    '["alpha"]'     # 給 Alice 的 agent
new_token alice-lead  '["approve"]' '["alpha"]'     # 給 Alice 自己在瀏覽器用
new_token runner-docs '["work"]'    '["alpha"]'     # 給一個 runner
```

- token 只會在回應裡出現這一次，資料庫只存雜湊。
- `projects` 限定 token 看得到的範圍，`["*"]` 代表全部。其他 project 的工作對它來說等於不存在。
- 名稱只能用小寫英文、數字、`.`、`_`、`-`。

撤銷某個名稱的所有 token：

```sh
curl -fsS -X DELETE $BATONLANE/v1/tokens/alice -H "Authorization: Bearer $BATONLANE_ADMIN_TOKEN"
```

接上 [LDAP 登入](builder.md#用-ldap-登入)後，就不用替大家發 token：每個人在網頁登入，自己連接 agent。有人離職時仍然要撤銷他的名稱，
因為已連接的 agent 最長 90 天內有效。沒有 LDAP 的話，要把他的兩個名稱都撤銷。

## 共用設備、workflow 與排程

**設備。** 同時只能給少數 ticket 使用的東西，要先登記。步驟如果用到沒登記的設備，會被拒絕。

```sh
curl -fsS -X PUT "$BATONLANE/v1/resources/testbed?capacity=2" -H "Authorization: Bearer $BATONLANE_ADMIN_TOKEN"
```

**workflow。** 有 `work` token 的人可以存草稿，通常由 agent 代勞。再到「工作流」頁送出審核，由同事[通過](builder.md#使用者怎麼用)。更簡單的做法是直接在網頁上建立。
repo 裡有一個[範例](../../examples/workflows/regression.yaml)：

```sh
python3 skill/batonlane-tickets/scripts/batonlane.py workflows --save examples/workflows/regression.yaml
```

**排程**會用啟用中的 workflow 定期建立 case，設定時需要 `approve` token：

```sh
curl -fsS -X PUT $BATONLANE/v1/schedules/nightly -H "Authorization: Bearer $APPROVE_TOKEN" \
  -H 'Content-Type: application/json' -d '{"cron": "0 22 * * 1-5", "timezone": "Asia/Taipei",
  "workflow": "regression", "project": "alpha", "title": "Nightly regression", "inputs": {"build": "nightly"}}'
```

server 停機期間錯過好幾次時，恢復後只補一次。下次執行時間和最近的錯誤可以在 `/#/schedules` 看到，這一頁不在選單裡。

## 通知

設定 `BATONLANE_WEBHOOK_URL` 之後，每次需要人處理時，server 會 POST 一段 JSON：

```json
{"kind": "review", "case": "C-3", "ticket": "T-12", "title": "Write the plan",
 "text": "Plan covers 38 cases", "url": "https://batonlane.example.com/#/cases/C-3"}
```

`kind` 有 `approval`、`review`、`question`、`failed`、`handoff`、`reminder`，以及 `workflow-review`（請你審核工作流）和 `workflow-decided`（審核結果）。後兩種沒有 `case` 和 `ticket`。送失敗會隔一段時間重送，間隔越來越長，
所以同一則可能收到兩次。大部分聊天工具有自己的格式，中間要放一個小程式轉換。

## 備份、還原與升級

所有資料都在 PostgreSQL，包括附上的檔案。

```sh
docker compose exec -T db pg_dump -U batonlane -Fc batonlane > batonlane-$(date +%F).dump
```

還原要先停 server，再倒進空的資料庫。**`dropdb` 會刪掉目前的資料。**

```sh
docker compose stop server
docker compose exec -T db dropdb -U batonlane batonlane
docker compose exec -T db createdb -U batonlane batonlane
docker compose exec -T db pg_restore -U batonlane -d batonlane --no-owner < batonlane-2026-01-31.dump
docker compose start server
```

升級前先備份，然後：

```sh
git pull && docker compose up -d --build --wait
```

最後請大家重跑一次安裝指令，讓 skill 跟 server 的版本一致。

## 遇到問題

| 看到的狀況 | 怎麼處理 |
|---|---|
| `set it in .env` | 缺少 `.env` 或內容不完整，重做步驟 1 |
| 改了 `.env` 之後出現 `password authentication failed` | 資料庫會保留第一次的密碼。用 `ALTER USER` 改掉，或把舊密碼放回來 |
| 其他電腦連不到 | 沒有反向代理時本來就是這樣，server 只聽 `127.0.0.1` |
| `missing or unknown token` | token 打錯或已撤銷，重發一個 |
| ticket 一直是 `ready`，沒有人領到 | 沒有 worker 具備它的 `requires`、它指派給了某人，或設備用滿了。`batonlane take T-12` 會說明原因；但它不檢查 `requires`，所以不會提到這一項 |
| 排程沒有動作 | 打開 `/#/schedules` 看「最近錯誤」。多半是 workflow 沒有啟用中的版本 |

看紀錄：`docker compose logs -f server`。監控數字：`/metrics`。
