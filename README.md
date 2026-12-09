# Agent Workflows

여러 프로젝트에서 재사용하는 사람·AI 협업 지침과 Compound Engineering(CE) 설정을 관리합니다.

## 내 프로젝트에서 사용하기

Git과 Python 3.10 이상이 필요합니다. 아래 예시에서 `my-project`는 적용할 Git 저장소입니다. 두 저장소를 같은 상위 폴더 아래에 나란히 둡니다. Windows에서 `python` 명령이 없으면 `py -3`, macOS나 Linux에서는 `python3`를 사용할 수 있습니다.

```sh
git clone https://github.com/tepero80/agent-workflows.git
cd my-project
python ../agent-workflows/scripts/workflow.py preview .
python ../agent-workflows/scripts/workflow.py apply .
python ../agent-workflows/scripts/workflow.py status .
```

1. `preview`에서 대상 경로, 지침 버전, 바뀔 파일을 확인합니다. 경로에 공백이 있으면 따옴표로 감쌉니다.
2. `apply`는 프로젝트의 `AGENTS.md`에 공통 구간을 추가합니다. 기존 팀 YAML은 그대로 두고 기본값과 다른 항목을 표시합니다. 새 프로젝트에는 팀 YAML을 만듭니다. `.gitignore`와 도입 버전 파일 `.agent-workflows.lock.json`도 확인하세요.
3. `status` 마지막에 `current`가 나오면 파일 도입이 끝났습니다. `git status --short`로 변경을 보고 프로젝트의 승인 절차에 따라 Git에 보관하세요. 새 기기에서는 이 프로젝트를 clone하면 채택한 지침도 함께 옵니다.

### Codex에 CE 연결하기

플러그인은 각 기기에 한 번 설치합니다. CLI에서는 아래 두 명령을 실행한 뒤 새 채팅을 여세요. Codex 앱에서는 **Plugins → Add marketplace**에서 소스 `EveryInc/compound-engineering-plugin`과 Git ref `compound-engineering-v3.39.0`을 지정하고 Compound Engineering을 설치합니다.

```sh
codex plugin marketplace add EveryInc/compound-engineering-plugin --ref compound-engineering-v3.39.0
codex plugin add compound-engineering@compound-engineering-plugin
```

도입한 프로젝트에서 새 채팅을 열고 **“현재 채팅에 ce-setup, ce-plan, ce-work, ce-noslop, ce-compound, ce-retro가 실제로 보이는지 확인해 줘”**라고 입력하세요. 도입 도구가 표시하는 `세션 미확인`은 이 새 채팅에서 별도로 확인할 항목입니다. 기준본 자체를 개선하려면 `agent-workflows` 폴더를 열어 작업합니다. [공식 설치 안내](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/README.md#codex-app)

### 갱신하거나 이전 버전으로 돌아가기

`my-project`의 상위 폴더에서 실행합니다. 먼저 `my-project/.agent-workflows.lock.json`의 `revision`을 보관합니다. 아래의 `REVISION`은 검토한 **실제 커밋 SHA**로 바꿉니다. 이전 버전으로 돌아갈 때는 보관한 SHA를 넣습니다. 처음 도입한 버전 이후의 커밋 중 도입 도구를 포함한 버전을 사용하세요.

```sh
git -C agent-workflows fetch origin
git -C agent-workflows switch --detach REVISION
python agent-workflows/scripts/workflow.py preview my-project
python agent-workflows/scripts/workflow.py apply my-project
python agent-workflows/scripts/workflow.py status my-project
```

프로젝트 고유 지침은 `AGENTS.md`의 관리 구간 밖에 둡니다. 구간을 직접 편집해 충돌이 나면 편집 내용을 구간 밖으로 옮기고 채택한 구간을 복원한 뒤 다시 미리 보세요. 처음 생성된 팀 YAML을 프로젝트가 직접 관리하려면 `preview my-project --keep-config`로 확인하고 `apply my-project --keep-config`를 실행하세요. 현재 팀 파일을 보존하고 이후 갱신에서도 그 파일의 소유권을 프로젝트에 둡니다. 개인 선호는 `.compound-engineering/config.local.yaml`에 둡니다. [설정별 설명](docs/ce-settings.md)

### 교훈과 회고 사용하기

- 결함을 고쳤다면 **“검증과 리뷰가 끝났어. 이번에 틀렸던 판단을 ce-compound로 남겨 줘”**라고 요청하세요. 회귀 검사가 이미 재발을 막는다면 그 검사가 교훈의 결과물입니다.
- 같은 환경 문제로 시간을 썼다면 **“이번 작업을 ce-retro로 돌아보고, 반복을 줄일 변경과 다음에 확인할 값을 제안해 줘”**라고 요청하세요. 제안을 검토하고 승인한 뒤 다음 작업에서 재발 횟수를 확인합니다.

[교훈 재사용 실험](docs/workflow-checks/learning-reuse.md) · [도입·복귀·새 세션 검증](docs/workflow-checks/fresh-checkout.md)

## 작업 위치

| 바꾸려는 것 | 작업 위치 |
|---|---|
| 분업, 검증, 인계, 사용자에게 결정을 요청하는 시점 | [공통 작업 지침](AGENTS.md) |
| CE 스킬의 팀 기본값 | [팀 설정](.compound-engineering/config.yaml) |
| 새 아이디어, 실험, 프로젝트 현황 | [NewIdeas](https://github.com/tepero80/NewIdeas) |
| 제품 코드, 릴리스, 복구, 사용자 이슈 | [NewIdeas의 프로젝트 목록](https://github.com/tepero80/NewIdeas#프로젝트-목록)에서 연결한 제품 저장소 |

## 공통 지침을 바꿀 때

어떤 의뢰에서 사람이 무엇을 다시 설명하거나 고쳐야 했는지 확인합니다. 제안한 지침을 대표 의뢰에 적용해 결과를 비교하고, 적용할 프로젝트에 필요한 부분을 반영합니다. 저장소마다 독립적으로 버전을 관리하므로 기준본을 바꾼 뒤에는 대상 프로젝트의 반영 여부도 확인합니다.

예를 들어 “이 조사에서 우리 업무 방식에 쓸 점을 찾아줘”라는 의뢰를 주고, 에이전트가 협업 방식에 적용할 제안과 근거를 돌려주는지 봅니다. 모델이나 CE 버전을 바꿨을 때도 같은 사례를 이용할 수 있습니다.

[작업 범위 인계 비교](docs/workflow-checks/scope-handoff.md)에는 같은 조사 의뢰에 사용자의 이전 결정을 한 줄 더했을 때의 응답과, 다음 실제 의뢰에서 사람의 수정 부담을 측정하는 방법이 있습니다.

## Codex Cloud에서 시작할 때

2026-12-06에 저장된 `ce` 환경에서 새 작업을 열어 확인했습니다. 새 주소로 조회한 원격 `main`은 `deb3a8c`였고, 시작 체크아웃은 개명 전 `7209c62`였습니다. CE 3.39.0 설치 캐시에 있던 `ce-plan`, `ce-work`, `ce-setup`, `ce-noslop` 네 스킬은 그 작업의 스킬 목록에 표시되지 않았습니다.

재검사 시 `git rev-parse HEAD`와 `git ls-remote https://github.com/tepero80/agent-workflows.git refs/heads/main`을 비교합니다. 최신 기준본만 확인하려면 체크아웃을 바꾸지 않고 `git fetch https://github.com/tepero80/agent-workflows.git main` 후 `git show FETCH_HEAD:AGENTS.md`로 읽을 수 있습니다. 환경의 설치·활성화 설정을 갱신한 뒤에는 새 Cloud 작업에서 체크아웃과 실제 스킬 목록을 각각 확인합니다.
