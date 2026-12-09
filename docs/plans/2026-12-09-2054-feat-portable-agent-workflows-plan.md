---
title: "agent-workflows 도입·갱신과 교훈 재사용 - Plan"
type: feat
date: 2026-12-09
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# agent-workflows 도입·갱신과 교훈 재사용 - Plan

## Goal Capsule

새 기기와 기존 제품 저장소에서 같은 버전의 협업 지침을 받아 쓸 수 있게 한다. 도입자는 무엇을 가져왔는지, 기존 권한이 보존됐는지, 새 세션이 이전 작업의 교훈을 실제로 사용했는지 확인할 수 있어야 한다. 배포 단위는 버전을 고정한 agent-workflows 파일과 별도로 설치한 CE 플러그인이다. 소비 저장소의 커밋·게시·병합은 그 저장소와 사용자가 정한 권한을 따른다.

## Product Contract

### Problem Frame

2026-12-09에 공개 `main`의 `b24a536cb96e91b58d30671d755d15dadfab860b`를 새로 체크아웃했다. 추적 파일은 README, AGENTS, 팀 YAML, 예제 YAML, gitignore, 범위 인계 비교 문서 등 6개다. 예제 YAML은 줄 끝을 정규화하면 설치된 CE 3.39.0 공식 템플릿과 일치한다. 배포 태그, 설치·갱신 도구, CI, 추적된 solutions 문서는 없었다. GitHub 템플릿 기능은 꺼져 있고 라이선스 파일은 없었다. 다른 팀에 재배포할 때 적용할 이용 조건은 소유자가 정할 사안이다. [조사 기준 트리](https://github.com/tepero80/agent-workflows/tree/b24a536cb96e91b58d30671d755d15dadfab860b)

| 확인한 사례 | 설계에 미치는 영향 |
|---|---|
| 12월 6일 Cloud 기록에서 원격 main과 시작 체크아웃이 달랐다. 캐시에 있던 필수 스킬 네 개도 작업 목록에 빠졌다. | 소스 버전과 실제 채팅에 로드된 스킬을 독립 검사한다. [당시 기록](https://github.com/tepero80/agent-workflows/blob/b24a536cb96e91b58d30671d755d15dadfab860b/README.md) |
| 공통 지침은 일반 작업을 로컬 커밋에서 마친다. Meetily는 로컬 커밋도 명시적 승인을 받는다. NewIdeas는 공통 여섯 키에 `ideate_output: md`를 더했지만 안내는 여전히 여섯 개라고 쓴다. | 기존 정책과 팀 설정을 통째로 덮어쓰면 안 된다. 문서의 활성 키와 실제 YAML을 대조한다. [Meetily 권한](https://github.com/tepero80/meetily-ko/blob/main/AGENTS.md#issues-prs-and-authorization) · [NewIdeas 설정](https://github.com/tepero80/NewIdeas/blob/main/.compound-engineering/config.yaml) · [설정 설명](https://github.com/tepero80/NewIdeas/blob/main/docs/ce-settings.md) |
| 공통 인계 시험은 2개 맥락 × 2개 조건에서 수행했다. 기존 결정을 받은 두 답만 여러 프로젝트를 명시했다. 원래 이탈은 재현되지 않았고 사람 검토 시간은 미측정이다. | 같은 의뢰를 새 세션에 주는 방법은 재사용한다. 설치 성공이나 비용 절감은 별도 증거가 필요하다. [공통 인계 비교](../workflow-checks/scope-handoff.md) · [NewIdeas 인계 비교](https://github.com/tepero80/NewIdeas/blob/main/docs/workflow-checks/project-handoff.md) |
| 열린 PR #4가 공통 YAML과 AGENTS를 건드린다. #2·#3은 자체 지식 저장소와 훅을 제안한다. | 구현 직전 최신 main과 PR 차이를 재확인한다. 이번 도입에는 자체 세션 수집기나 Knowledge Factory를 의존성으로 추가하지 않는다. [#4](https://github.com/tepero80/agent-workflows/pull/4) · [#2](https://github.com/tepero80/agent-workflows/pull/2) · [#3](https://github.com/tepero80/agent-workflows/pull/3) |

### Requirements

- R1. 새 기기에서 기준본 자체를 여는 경우와 기존 제품에 공통 지침을 들이는 경우에 각각 출발점, 버전, 검증 방법을 제공한다.
- R2. 기존 프로젝트 지침·권한·로컬 설정을 보존한다. 재실행, 갱신 충돌, 이전 버전으로의 복귀 결과를 확인할 수 있어야 한다.
- R3. CE의 설정별 적용 범위, 기본값과 팀 선택의 차이, 비용이나 외부 전송을 여는 선택을 도입자가 알 수 있게 한다.
- R4. 검증된 교훈이 다음 작업의 검사나 판단에 쓰이게 하고, 회고로 도입한 환경 개선의 효과를 다음 실제 작업에서 확인한다.

### Scope Boundaries

첫 적용 대상은 Codex에서 여는 Git 저장소다. 다른 에이전트 호스트의 전용 지침, 조직 전체 배포, GitHub 템플릿 활성화와 자동 회고 일정은 후속 결정으로 둔다. Windows·Linux의 파일 배포 성공과 Codex Cloud에서의 실제 사용 성공은 각각 기록한다.

## Planning Contract

### Assumptions

첫 사용자는 본인 또는 기존 협업자로 가정한다. 최초 시범 적용 대상으로 빈 저장소, NewIdeas형, Meetily형을 제안한다. 실제 제품 저장소 변경이나 외부 태그·릴리스 발행은 별도 권한이 생긴 뒤 수행한다. 구현 전에는 아래 도구와 시험 모두 제안 상태다.

### Key Technical Decisions

- KTD1. 공통 정책 본문은 한 곳에서 관리하고 기준본의 AGENTS와 소비자의 AGENTS에 동일한 관리 구간을 둔다. 소비 저장소에는 본문이 실제로 남아 오프라인 세션에서도 읽힌다. 기준본 전용 안내와 제품 규칙은 구간 밖에 둔다. 권한이 다른 기존 저장소에는 소비자의 명시적 승인 규칙이 우선한다는 문장을 구간 안에 포함한다.
- KTD2. 첫 배포는 고정 Git 커밋에서 로컬로 받은 도입 도구를 사용한다. GitHub의 템플릿 생성만으로는 기존 제품의 갱신을 처리할 수 없다. 판별하기 어려운 기존 지침은 차이를 보여 주고 사용자가 정리한 기준 상태를 등록한다. 팀 설정은 신규 파일 생성 또는 명시적인 키별 합의로 다룬다. 자동 의미 병합을 약속하지 않는다.
- KTD3. 실험적인 Compound Pack은 후순위다. 선언한 pack의 상황별 규칙을 계획·리뷰가 인용할 수 있지만 원격 소스를 못 읽으면 경고 후 계속 진행할 수 있다. 핵심 권한은 제품 체크아웃에 둔다. 두 제품에서 반복 검증한 분야별 규칙이 생기면 고정 SHA로 한 개만 시험하고, 인용 여부와 실제 위반 발견을 각각 비교한다. [CE 3.39.0 Packs](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/packs.md)
- KTD4. 도입 가능한 공통 파일과 기기별 관찰 기록을 구분한다. `config.local.yaml`, 인증 자료, `.context/compound-engineering/`, 대화 원문은 배포 대상에서 제외한다. 프로젝트가 채택한 검사·표준·교훈과 검토 가능한 요약만 Git으로 전달한다.

### 설계 개요

| 동작 | 읽는 대상 | 결과 |
|---|---|---|
| 첫 도입 | 고정한 기준본, 대상 저장소의 AGENTS·팀 YAML·ignore | 미리보기 → 적용할 변경 확인 → 대상 저장소에 공통 구간과 도입 버전 기록 |
| 갱신·복귀 | 마지막 채택 버전, 현재 대상, 원하는 버전 | 동일 상태는 무변경. 로컬 수정은 충돌로 표시. 전체 검사 후 한 번에 반영하거나 원래 상태 복원 |
| 지식 재사용 | 실제 결함·환경 문제, 검증 기록 | 제품에서 교훈 검증 → 새 작업에서 사용 → 복수 제품에 적용 근거가 생기면 공통 지침 후보로 제안 |

## Implementation Units

### U1. 배포 범위와 CE 설정을 고정한다 — R1, R3

`README.md`, `AGENTS.md`, `.compound-engineering/config.yaml`, `.compound-engineering/config.example.yaml`, `.gitignore`에서 기준본 전용 설명과 배포 내용을 표시한다. README 첫 화면에서 기준본 열기, 빈 저장소 도입, 기존 저장소 도입 경로를 고른다. 플러그인 태그와 지침 커밋은 각각 표기한다. 새 환경의 Codex 앱·CLI 설치 안내는 고정 태그의 공식 문서에 연결한다. Cloud는 환경 게시 후 새 작업에서 로드 여부를 확인한다. 다른 호스트에서는 로컬 Codex 세션 경로나 계정명을 요구하지 않는다. [CE 설치](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/README.md#codex-app) · [업그레이드](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/install/upgrading.md)

`docs/ce-settings.md`에 아래 결정을 기록한다. CE 3.39.0의 공식 예제와 폐기 키 목록을 기준으로 템플릿을 갱신한다. 주석 예제 전체를 팀 활성 설정으로 복사하지 않는다. [설정 가이드](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/configuration.md) · [setup 가이드](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/ce-setup.md)

| 항목 | CE 기본 → 조사한 공통값 | 도입 제안 |
|---|---|---|
| `plan_skip_scoping_confirm` | false → true | 현재 팀 편의를 보존한다. 새 팀에 차이를 표시하고 대상·권한 등 실제 미결 결정은 묻는다. |
| `cross_model_review_mode`, `work_engine_mode` | auto → off, off → off | 자동 외부 모델 호출을 기본 경로에서 제외한다. 로컬 리뷰를 유지하고 다른 제공자·모델·effort는 소비자가 선택한다. |
| `auto_babysit` | true → true | 열린 PR의 감시 비용을 설명한다. 푸시나 PR 작성 권한은 별도로 확인한다. |
| `pr_teaching_section`, `pr_teaching_archive` | true → true, false → true | 기존 팀 교육 정책을 유지한다. 보관 대상은 해당 PR의 개념 설명이다. 교훈 재사용의 성과는 별도로 측정한다. |
| `docs_root`, 출력 형식 | docs 기본, ideate HTML, brainstorm·plan Markdown | 팀에 지정된 문서 루트를 사용한다. 잘못된 루트는 오류로 알린다. NewIdeas의 Markdown 선호 등 제품별 선택은 보존한다. |
| 모델·리뷰·구현 엔진의 세부 키, `packs` | 팀에서 미지정 | 호스트별 모델 ID와 사용 가능한 엔진은 개인·팀의 명시적 선택으로 둔다. Pack은 KTD3 조건에서만 평가한다. |
| Pulse, Sweep, Promote 관련 키 | 팀에서 미지정 | 분석·결제·피드백 소스, 쓰기 승인, 비용을 정한 제품만 사용한다. 공통 도입이 서비스 연결이나 스케줄을 만들지 않는다. |

일반 설정 우선순위는 개인 설정 → 팀 설정 → 스킬 기본값이다. 목록·맵은 키 단위로 교체하고 `packs`는 두 파일의 선언을 합친다. `docs_root`는 팀 파일만 읽는다. `ce-setup`은 예제 파일을 갱신하고 무인 실행이 게시까지 이어질 수 있다. 첫 진단은 읽기 전용으로 만들고, 실제 설정 변경은 별도 동작으로 둔다. `CODING_STANDARDS.md`·`REVIEW.md`는 기존 프로젝트 규칙과 실제 리뷰 사례가 있을 때 해당 제품에서 작성한다. `docs_root` 아래 solutions 위치를 프로젝트 지침에서 안내한다.

**검증** — `tests/test_workflow_distribution.py`에서 공식 태그 예제와 배포 예제의 차이, 활성 키 목록과 설명 불일치, 폐기 키, ignore 누락을 검출한다. 마지막 커밋에 근거한 판정과 제품별 추가 키를 구분한다. 단순 옵션 수 집계에 주석 속 명령 인자가 섞이지 않게 한다.

### U2. 기존 저장소에서도 안전하게 도입·갱신한다 — R1, R2 (U1 이후)

`scripts/workflow.py`는 고정 버전의 기준본에서 실행한다. 적용 대상은 명시한 저장소 루트다. 기본 동작은 변경할 파일·설정 키·충돌을 출력하는 미리보기다. 명시적 적용 시에만 파일을 쓴다. `.agent-workflows.lock.json`에 출처, 채택 커밋, 관리 구간·파일의 기준 해시와 합의한 팀 설정 키를 기록한다. 새 저장소는 필요한 파일만 생성한다. 기존 저장소에서는 정책의 우선순위·중복을 눈으로 대조할 첫 미리보기를 제공한다. 기존 팀 YAML이 있으면 제안한 키 차이를 보여 주고 기존 파일을 유지하는 도입도 허용한다. 개인 YAML은 읽거나 수정할 필요가 없다. 도구의 첫 사용 예는 대상 경로를 명시한 미리보기, 승인한 변경의 적용, 설치 상태 확인 세 가지로 제한한다. 기준본 자체에서 실행할 때와 소비 저장소에 실행할 때의 결과를 README 예시에 각각 싣는다.

파일을 모두 검사한 뒤 변경한다. 관리 구간에 손댄 흔적, 중복·깨진 표식, 저장소 밖으로 이어지는 링크, 예상과 다른 기준 버전은 대상과 해결 방법을 표시하고 쓰기 전에 중단한다. 여러 파일 중간에 실패하면 기존 파일과 잠금 기록을 함께 복원한다. 같은 대상의 동시 적용은 직렬화한다. 이전 커밋으로 복귀할 때도 같은 비교 절차를 거치므로 도입 후 작성한 제품 규칙이 남는다.

**검증** — `tests/test_workflow_distribution.py`에서 빈 저장소, 기존 한국어 지침·추가 YAML 키, 미추적 사용자 파일, 공백 경로, LF/CRLF를 다룬다. 같은 버전 두 번째 적용은 diff 0, 관리 밖 편집 후 갱신은 편집 보존, 관리 안 편집은 전체 무변경, 중간 실패 후 재시도 및 이전 버전 복귀는 기대 파일·해시 일치여야 한다. 커밋·푸시·인증 변경은 도입 도구의 동작에 포함하지 않는다.

### U3. 올바른 체크아웃과 실제 스킬 로드를 확인한다 — R1, R3 (U1 이후)

`README.md`와 `docs/workflow-checks/fresh-checkout.md`에 사용 환경별 확인 절차를 둔다. 읽기 전용 진단은 대상 루트·도입 커밋·팀 설정·로컬 설정 제외 상태를 출력하고 필수·선택 기능을 구분한다. Git·배포 도구 런타임의 누락은 해당 명령의 전제조건으로 알려 준다. gh·브라우저·외부 모델 CLI 등은 그 기능을 요청할 때만 필요하다. Windows 순정 셸에서 Bash 전용 CE 검사를 무조건 호출하지 않는다.

새 Codex 작업에서 실제 노출된 `ce-setup`, `ce-plan`, `ce-work`, `ce-noslop`, `ce-compound`, `ce-retro`를 확인한다. 인벤토리를 보지 못하는 독립 CLI는 **세션 미확인**을 출력한다. Cloud의 선택된 지침 커밋·작업 HEAD와 실제 로드를 따로 남긴다. 누락 시 재설치·환경 게시·새 채팅 후 재확인할 지점을 안내한다. 임의의 최신 main과 다르다는 이유로 정상적인 고정 버전을 실패 처리하지 않는다.

**검증** — `tests/test_workflow_distribution.py`에서 정상 고정 SHA, 잘못된 checkout, CE 미설치, 잘못된 `docs_root`, 선택 도구 누락의 메시지·종료 상태를 확인한다. Cloud의 스킬 캐시만 존재하는 사례는 실제 세션 미확인으로 기록한다. CI 결과와 실제 새 채팅 결과를 독립 증거로 남긴다.

### U4. 교훈이 다음 작업에서 쓰이고 회고 결과를 다시 측정하게 한다 — R4 (U1 이후)

`AGENTS.md`의 기존 자동 capture 조건을 유지하고 `docs/workflow-checks/learning-reuse.md`에 아래 두 사례와 평가 기준을 추가한다.

| 계기 | 조치와 저장 위치 | 효과 확인 |
|---|---|---|
| 해결·검증한 작업에서 기존 판단이 틀렸음 | 리뷰 후 커밋 전에 `ce-compound mode:non-interactive`. 기존 테스트·린트, 기존 표준, 제품 문서 루트의 solutions 순으로 가장 작은 유효한 형태를 찾는다. 이미 방지한 중복 사례는 생략할 수 있다. | 시험용 복사본에서 같은 결함을 되살리면 검사가 실패하고 수정본에서는 통과하는지 본다. 문서가 적절한 사례라면 이전 채팅이 없는 세션이 관련 교훈을 찾아 실제 계획이나 검토 결정을 바꾸는지 확인한다. [ce-compound](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/ce-compound.md) |
| 환경 때문에 같은 일을 되풀이함 | 해당 세션에서 `ce-retro`로 원인·비용·수정 후보를 검토한다. 과거 세션을 볼 때는 사용자가 범위를 지정한다. 승인된 환경 개선만 검증하고, 대상 제품·표준 담당자에게 나머지를 넘긴다. | 다음 유사 작업에서 같은 실패·재설명 횟수를 확인한다. 사람이 직접 알려준 검토 시간만 기록한다. 후속 사례가 없으면 미측정으로 두고, 반복 이득이 확인된 규칙만 공통 후보로 올린다. [ce-retro](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/ce-retro.md) |

회고의 로컬 원장은 같은 주 체크아웃의 worktree가 공유한다. 다른 기기의 clone으로 옮길 대상은 채택한 변화와 요약 근거다. 오래되거나 중복된 교훈은 범위를 정한 compound refresh에서 다시 확인한다. 무인 refresh의 PR 경로를 고려해 캡처 규칙에 자동 연결하지 않는다. 검증 실패·빈 교훈 저장소·기록 생략도 결과로 남길 수 있다.

**개발 흐름 예시** — 기존 팀 설정의 한 항목이 갱신 중 사라졌다는 결함을 대표 작업으로 삼는다. 구현 전 실패 사례를 고정하고, 수정 후에는 배포 시험과 제품 고유 검사를 실행한다. 변경 크기에 맞게 단순화·코드 리뷰를 거친 뒤 검증 명령과 결과를 남긴다. 지침은 “변경이 필요하면 로컬 커밋”과 같은 포괄적 권한을 주지 않는다. Meetily형 작업에서 명시 승인이 없으면 검증 결과와 diff에서 멈춘다. 다음 세션은 같은 키를 포함한 갱신에서 회귀 검사를 실행해야 한다. 이미 이 검사가 원인을 충분히 설명하면 새 교훈 문서 수가 0이어도 합격이다.

**검증** — 인계 비교처럼 같은 과제와 모델·설정으로 새 세션을 나눈다. 대상 사례와 무관한 작업을 대조군으로 둔다. 교훈 인용 여부와 실제 결정·검사 결과를 각각 기록한다. 또 한 번의 환경 개선에는 재현 조건, 승인 상태, 검증 결과, 다음 측정값을 남긴다. 한 번의 성공으로 전체 생산성 향상을 주장하지 않는다.

### U5. 배포 전 검수와 되돌리기를 한 번 끝까지 시험한다 — R1–R4 (U2–U4 이후)

`.github/workflows/workflow-distribution.yml`에서 Windows·Linux의 일회용 저장소에 동일한 배포 시험을 실행한다. Python 배포 도구를 채택하면 표준 진입점은 `python -m unittest discover -s tests`로 한다. 네트워크가 없는 파일 적용 시험과 공식 태그 예제 갱신 확인을 분리한다. 오프라인 시험은 고정된 두 버전의 로컬 fixture를 사용한다.

`docs/workflow-checks/fresh-checkout.md`에 사용 버전·환경·증거 링크·관측되지 않은 항목을 남긴다. 새 프로젝트 → 기존 프로젝트 → 이전 SHA 복귀 순으로 검증한다. NewIdeas형에서는 제품 목록, 아이디어 저장 위치, 7번째 YAML 키를 보존한다. Meetily형에서는 커밋 승인·Tauri 검증을 보존한다. 실제 프로젝트에 반영할 때는 해당 유지보수자가 diff를 확인한다. 지원 표시는 실제 통과한 환경에만 붙인다. CE 버전 변경 때마다 공식 템플릿·폐기 키·설치 안내를 다시 대조하고 같은 시험을 반복한다.

## Verification Contract

| 시나리오 | 합격 기준 |
|---|---|
| 새 기기, CE 미설치 / 캐시만 존재 / 실제 새 세션에 로드 | 각 상태를 구분한다. 지침 SHA와 실제 스킬 확인이 모두 충족된 환경만 사용 확인으로 표시한다. |
| 첫 설치 / 재실행 / 기존 소비자 충돌 / 복귀 | 첫 설치 후 두 번째 diff 0. 충돌 시 부분 쓰기 0. 복귀 뒤 관리 밖 파일·편집과 제품 승인 규칙 보존. |
| 설정과 게시 권한 | 설정 설명이 공식 태그 및 소비자의 실제 값과 맞는다. 설정 도입과 진단만으로 커밋·푸시·PR 또는 다른 제공자 호출이 발생하지 않는다. |
| 새 세션에서 교훈 및 회고 활용 | 시험용으로 다시 넣은 결함이 검출되거나 관련 계획 결정이 달라진 근거가 있다. 회고 조치와 뒤이은 실제 관측을 연결한다. 미측정은 별도로 표시한다. |

## Definition of Done

기준본과 첫 소비자가 같은 도입 버전을 가리키고, 기존 소비자 두 유형과 빈 저장소의 도입·재실행·충돌·복귀 시험이 통과한다. 새 로컬 세션과 Cloud의 증거를 따로 남긴다. 접근할 수 없었던 환경은 지원 검증 대기로 표시한다. 후속 실제 의뢰가 있어야 판단할 회고 효과는 담당자와 관측 조건을 남기고, 해당 의뢰가 끝났을 때 평가한다. 태그·PR·다른 저장소 반영은 각 작업의 게시 권한이 있을 때 진행한다.
