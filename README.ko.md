<div align="center">

<img src="docs/images/logo.svg" width="72" alt="Batonlane logo">

# Batonlane

**Claude Code, Codex, OpenCode가 함께 쓰는 셀프 호스팅 티켓 큐 및 워크플로 인계 서버**

[![License: Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-1b4b9b)](LICENSE)
![Status: early](https://img.shields.io/badge/status-early-orange)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-1b4b9b)
![PostgreSQL 15+](https://img.shields.io/badge/PostgreSQL-15+-1b4b9b)

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어**

[빠른 시작](#빠른-시작) · [작동 방식](#작동-방식) · [문서](#문서) · [현재 상태](#현재-상태)

</div>

Batonlane은 사람과 AI 코딩 에이전트가 오래 걸리는 일을 함께 끝낼 수 있게 해 줍니다. 한 사람이 Claude Code에서 시작한 일을 동료가 Codex에서 이어받고,
또 다른 사람이 브라우저에서 검토하며, 오래 걸리는 단계는 밤사이 무인 워커가 처리합니다. 모두가 같은
[에이전트 스킬](skill/batonlane-tickets/SKILL.md) 하나만 설치하면 되고, MCP 서버나 플러그인은 설정할 필요가 없습니다.

작업 상태는 대화가 아니라 여러분의 서버에 저장됩니다. 어떤 세션이든 버려도 괜찮습니다. 다음 사람은 자신이 쓰는 도구에서 티켓을 받아
지금까지의 결정과 만들어진 파일을 확인할 수 있습니다.

<a href="docs/video/batonlane-en.mp4"><img src="docs/images/video-en.png" width="640" alt="소개 영상 보기(85초, 영어, 영어 자막 포함)"></a>

[소개 영상 보기(85초, 영어, 영어 자막 포함)](docs/video/batonlane-en.mp4). [중국어 버전](docs/video/batonlane-zh-TW.mp4)도 있습니다.

![워크플로 작성 화면. 왼쪽은 인터뷰, 오른쪽은 완성된 단계와 각 단계의 스킬 및 담당자](docs/images/builder-en.png)

## 왜 Batonlane인가

| 팀이 코딩 에이전트를 쓸 때의 문제 | Batonlane을 쓰면 |
|---|---|
| 맥락이 한 사람의 채팅에 갇혀 있다 | 단계가 끝날 때마다 요약, 결정, 다음 할 일, 위험, 파일을 인계로 남긴다 |
| 사람마다 선호하는 도구가 다르다 | Claude Code, Codex, OpenCode가 같은 큐에서 티켓을 받는다 |
| 누가 무엇을 승인했는지 알 수 없다 | 승인 게이트, 지정된 검토자, 고쳐 쓸 수 없는 이력 |
| 팀마다 만든 스킬을 다른 사람이 찾지 못한다 | git 저장소에서 읽어 오는 하나의 카탈로그 |
| 일하는 절차가 사람들의 머릿속에만 있다 | 인터뷰를 거쳐 누구나 시작할 수 있는 워크플로로 만든다 |

**잘 맞는 경우:** 테스트 주기, 릴리스, 문제 조사처럼 여러 사람을 거치며 몇 시간에서 며칠이 걸리는 일. **맞지 않는 경우:** 혼자 한 세션에서
끝낼 수 있는 일. 그럴 때는 에이전트 자체의 작업 목록으로 충분합니다.

## 기능

- **공유 티켓 큐.** 의존 관계, 우선순위, 재시도, 예약 실행, 공용 장비의 동시 사용 제한을 지원합니다.
- **에이전트와 사람 사이의 인계.** 단계를 동료에게 넘기거나, 두 시간 뒤로 미루거나, 이유를 적어 이전 단계로 되돌릴 수 있습니다.
- **결정은 사람이 합니다.** 브라우저에서 승인하고, 검토하고, 질문에 답합니다. 사용자가 연결한 에이전트는 승인할 수 없습니다.
- **워크플로 작성 화면.** 일하는 방식을 묻고, 단계에 맞는 스킬을 찾고, 빠진 것을 보여 줍니다. OpenAI 호환 언어 모델을 연결할 수 있고,
  모델이 없으면 내장된 질문을 사용합니다.
- **웹 페이지에서 단계 실행.** 자신의 에이전트가 없어도 내장 에이전트와 함께 단계를 진행할 수 있습니다. 허용한 MCP 서버를 통해 작업하고, 변경하기 전에 항상 묻습니다. 언어 모델이 필요합니다.
- **스킬 카탈로그.** 모든 팀의 `SKILL.md` 폴더를 모으고, 누군가의 사본이 오래되면 알려 줍니다.
- **무인 워커.** runner가 컨테이너 안에서 티켓을 받아 에이전트나 직접 만든 스크립트를 실행합니다.
- **내부 네트워크에서 실행.** 상태를 갖지 않는 서버 하나와 PostgreSQL이면 되고, Docker나 Kubernetes에 배포합니다. LDAP 또는
  Active Directory로 로그인합니다. 화면은 영어와 번체 중국어로 제공되며 한국어는 아직 없습니다.

## 작동 방식

```mermaid
flowchart LR
  subgraph tools["각자의 도구"]
    CC["Claude Code"]
    CX["Codex"]
    OC["OpenCode"]
  end
  RUN["Runner<br/>무인"]
  WEB["브라우저<br/>작성, 승인, 답변"]
  subgraph server["여러분의 서버"]
    API["Batonlane<br/>큐, 스케줄러, 웹 화면"]
    DB[("PostgreSQL")]
  end
  CC -->|skill| API
  CX -->|skill| API
  OC -->|skill| API
  RUN --> API
  WEB --> API
  API --- DB
```

1. **작성:** 브라우저에서 워크플로를 만들거나 [YAML](examples/workflows/regression.yaml)로 작성합니다.
2. **시작:** Batonlane이 케이스를 만들고 단계마다 티켓을 하나씩 준비합니다.
3. **작업:** 에이전트에게 "다음에 뭘 하면 돼?"라고 물어보세요. 에이전트가 티켓을 받아 일을 하고, 파일을 첨부하고, 인계를 작성합니다.
4. **결정:** 게이트가 있는 단계에서는 사람이 승인하거나 되돌려 보냅니다.
5. **이어가기:** 다음 단계는 필요한 정보와 함께 다음 사람의 도구로 넘어갑니다.

!["Review" 화면. 동료의 결과와 보고서를 보고 승인하거나 돌려보낼 수 있다](docs/images/review-en.png)

### 용어

| 용어 | 의미 |
|---|---|
| **case** | 하나의 전체 작업. 예: "빌드 12 검증" |
| **ticket** | 케이스의 한 단계. 한 번에 한 워커만 가질 수 있음 |
| **lease** | 티켓을 갖는 기한부 권리. 사라진 워커는 권리를 잃고, 늦게 돌아온 워커는 쓸 수 없음 |
| **handoff** | 워커가 남기는 인계 내용: `summary`, `decisions`, `next`, `risks` |
| **workflow** | 티켓을 만드는, 버전이 있는 YAML 템플릿 |
| **gate** | 단계가 시작되기 전에 사람이 승인하거나, 끝난 뒤에 검토함 |
| **resource** | 동시에 쓸 수 있는 수가 정해진 공용 장비 |

완료된 티켓은 다시 열리지 않습니다. `rework`는 다시 해야 할 단계를 복사하므로 이력이 그대로 남습니다.

## 빠른 시작

Docker와 Compose가 필요합니다. 다음 명령은 가상의 사용자와 스킬로, 언어 모델 없이 Batonlane을 시작합니다.

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

`http://localhost:8080`을 열고 `alice` / `alice-demo`로 로그인한 다음 *Workflows → New workflow*를 선택하세요.

**에이전트를 연결합니다.** Python 3.9 이상이 필요합니다.

```sh
curl -fsSL http://localhost:8080/install.py | python3 -
python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py login --url http://localhost:8080
```

브라우저에서 코드를 확인한 뒤 에이전트에게 "다음에 뭘 하면 돼?"라고 물어보세요. Codex는 기본적으로 네트워크를 차단하며 `localhost`에도
연결하지 못합니다. [Codex 설정](docs/en/agents.md#codex)을 참고하세요.

**처음이신가요?** [첫걸음](docs/en/quickstart.md)(영어)에서 작업 하나를 Alice에서 Bob으로 넘기고 다시 돌려받는 과정을 약 10분 만에
따라 해 볼 수 있습니다. 이어서 [예제](examples/README.md)(영어)도 실행해 보세요.

**실제로 사용하려면** 서버에 DNS 이름과 HTTPS를 준비하고 회사 디렉터리를 연결하세요. [서버 설치](docs/en/install.md)부터 시작하면 됩니다.

## 문서

자세한 문서는 영어와 번체 중국어로만 제공됩니다.

| 안내서 | 내용 |
|---|---|
| [첫걸음](docs/en/quickstart.md) | 내 컴퓨터에서 약 10분, 언어 모델 불필요 |
| [예제](examples/README.md) | 바로 가져다 쓰는 작은 워크플로: 되돌리기, 승인, 병렬 단계, 스크립트 워커 |
| [서버 설치](docs/en/install.md) | Docker, Kubernetes, 토큰, 예약 실행, 알림, 백업, 업그레이드 |
| [에이전트 연결](docs/en/agents.md) | 스킬 설치, 에이전트 간 인계 방법, 무인 워커 |
| [워크플로 작성](docs/en/builder.md) | 인터뷰, LDAP 로그인, 스킬 카탈로그, 언어 모델 연결 |
| [웹 페이지에서 단계 실행](docs/en/web-steps.md) | 다른 시스템 연결, 신원, 확인 |
| [기술 참조](docs/en/technical.md) | 구조, 상태, 스케줄링 규칙, HTTP API, 데이터베이스, 보안 |
| [검증 기록](docs/en/acceptance.md) | 테스트 결과와 아직 아무도 시도하지 않은 것 |

## 현재 상태

Batonlane은 초기 단계의 소프트웨어입니다. 자세한 내용은 [검증 기록](docs/en/acceptance.md)에 있습니다.

| 확인함 | 아직 시도하지 않음 |
|---|---|
| 실제 Claude Code, Codex, OpenCode를 거친 인계 한 차례(한 사람이 조작) | 여러 사람으로 이루어진 팀의 사용 |
| 사람이 하는 모든 단계(브라우저 자동 테스트) | 프로젝트 외부 사람의 사용 |
| OpenLDAP 및 Samba의 Active Directory로 로그인 | Microsoft의 Active Directory |
| 내장된 질문과 가짜 모델을 사용한 인터뷰 | 실제 언어 모델을 사용한 인터뷰 |
| 스크립트를 실행하는 runner | 실제 모델을 사용하는 runner |
| Kubernetes 매니페스트 검증 | 실제 클러스터, Windows, macOS |

빠른 시작은 Docker로 처음부터 끝까지 실행해 보았습니다. 다만 Debian 패키지 서버에 접속할 수 없어 서버와 데모 디렉터리에는 다른 베이스
이미지를 사용했습니다. 실패하면 [이슈를 등록](https://github.com/tarotw/batonlane/issues)해 주세요.

## 보안상의 한계

- **게이트는 절차를 관리할 뿐, 각자가 할 수 있는 일을 제한하지 않습니다.** `work` 토큰이 있는 사람은 게이트가 없는 케이스를 만들 수 있습니다.
  위험한 작업은 그 작업을 실행하는 시스템에서 보호하세요.
- **runner는 자신이 실행한 에이전트에게 토큰을 넘기고,** 그 에이전트의 확인 프롬프트를 끕니다. 반드시 컨테이너 안에서 실행하고,
  프로젝트가 제한된 전용 토큰을 사용하세요.
- **`/metrics`, `/install.py`, `/skill.tar.gz`는 로그인이 필요 없습니다.** 서버를 내부 네트워크에 두거나 ingress에서 이 경로를 차단하세요.
- `lab` 같은 capability는 작업을 배정하는 데 쓰일 뿐, 권한이 아닙니다.

## 자주 묻는 질문

<details>
<summary><b>어떤 코딩 에이전트에서 쓸 수 있나요?</b></summary>

Claude Code, Codex, OpenCode에서 테스트했습니다. `SKILL.md`를 읽고 명령을 실행할 수 있는 다른 도구에서도 작동할 것입니다. 그 밖의 경우에는
[HTTP API](docs/en/technical.md#http-api)를 사용할 수 있습니다.
</details>

<details>
<summary><b>MCP 서버가 필요한가요?</b></summary>

아니요. 스킬은 설명서와 의존성이 없는 Python 스크립트 하나로 이루어져 있으며, 서버와 HTTP로 통신합니다.
</details>

<details>
<summary><b>언어 모델이나 API 키가 필요한가요?</b></summary>

아니요. 각자 자신의 에이전트를 사용하고, 워크플로 작성 화면에는 내장된 질문이 있습니다. 모델을 연결하면 인터뷰가 더 유연해집니다. 에이전트를
실행하는 무인 워커의 경우에는 그 에이전트가 모델에 접근할 수 있어야 합니다.
</details>

<details>
<summary><b>제 대화를 읽나요?</b></summary>

에이전트와 나눈 대화는 업로드되지 않습니다. Batonlane은 에이전트가 티켓에 작성한 내용과 첨부한 파일을 저장합니다.
</details>

## 설정

| 변수 | 용도 |
|---|---|
| `BATONLANE_DATABASE_URL`, `BATONLANE_ADMIN_TOKEN` | 필수. 관리자 토큰은 다른 토큰을 발급할 때만 사용 |
| `BATONLANE_PUBLIC_URL` | 설치 스크립트와 링크에 들어가는 주소. DNS 이름을 사용 |
| `BATONLANE_WEBHOOK_URL`, `BATONLANE_REMIND_HOURS` | 사람이 필요할 때 POST를 받는 주소, 첫 알림까지의 시간(기본값 24) |
| `BATONLANE_LDAP_*`, `BATONLANE_LLM_*`, `BATONLANE_CATALOG_*` | 로그인, 언어 모델, 스킬. [워크플로 작성](docs/en/builder.md) 참고 |
| `BATONLANE_TICK_SECONDS`, `BATONLANE_DB_POOL` | 기본값 5와 10 |
| `BATONLANE_URL`, `BATONLANE_TOKEN`, `BATONLANE_AGENT`, `BATONLANE_CAPABILITIES`, `BATONLANE_TICKET_TIMEOUT`, `BATONLANE_LEASE_SECONDS` | runner용 |

## 개발

| 폴더 | 내용 |
|---|---|
| `server/` | HTTP API, 스케줄러, 웹 화면. Python 3.12 이상, FastAPI, PostgreSQL 15 이상 |
| `skill/batonlane-tickets/` | 스킬과 명령줄 클라이언트. Python 표준 라이브러리만 사용 |
| `runner/` | 무인 워커 |
| `deploy/` | Dockerfile과 Kubernetes 매니페스트 |

```sh
uv sync && uv run playwright install chromium
docker run -d --name batonlane-test-db -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1:5433:5432 postgres:17
BATONLANE_TEST_DSN=postgresql://postgres@localhost:5433/postgres uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

테스트는 자체 데이터베이스를 만들고 삭제하며, 언어 모델이 필요 없습니다. OpenLDAP의 `slapd`가 설치되어 있으면 로그인도 테스트하고, 없으면 해당
테스트를 건너뜁니다. `BATONLANE_TEST_CHROMIUM`으로 이미 설치된 Chromium을 지정할 수 있습니다.
[`service.py`](server/batonlane_server/service.py)를 수정하기 전에 파일 맨 위의 주석을 읽어 주세요. 스케줄러의 정확성은 그 잠금 규칙에 달려 있습니다.

버그 신고, 질문, 번역 수정은 [이슈](https://github.com/tarotw/batonlane/issues)나 pull request로 보내 주세요.

## 라이선스

[Apache License 2.0](LICENSE)
