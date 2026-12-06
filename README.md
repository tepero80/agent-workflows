# Agent Workflows

여러 프로젝트에서 재사용하는 사람·AI 협업 지침과 Compound Engineering(CE) 설정을 관리합니다.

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
