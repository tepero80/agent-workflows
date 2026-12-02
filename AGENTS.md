# 개발 흐름

일반 문장으로 들어온 요청을 설치된 Compound Engineering(CE) v3.39.0 스킬에 연결한다. Codex 카탈로그에 등록된 스킬의 실제 경로에서 `SKILL.md`를 읽고, 실행하는 단계에 필요한 참조를 읽는다. 계획과 구현에는 사용자가 이미 합의한 결정과 범위를 넘겨준다.

## 작업에 맞는 스킬

- 방향 탐색은 `ce-ideate`, 제품 결정이 필요한 요구사항은 `ce-brainstorm`, 원인을 모르는 결함은 `ce-debug`를 사용한다. 진단만 요청했으면 진단에서 마친다.
- 구현 준비가 된 계획이 있으면 `ce-work`로 이어간다. 계획이 없으면 새 공개 인터페이스나 진입점, 기존 계약 변경, 또는 별도로 검증할 구현 단위가 둘 이상인 요청에 **먼저 `ce-plan`**을 사용한다. 요구사항이 선명해도 이 순서는 적용된다. 예를 들어 라이브러리 변경과 별도 CLI 추가는 각각 검증할 구현 단위다. 기존 함수의 한 가지 동작과 그 회귀 테스트처럼 단일 변경인 요청은 바로 `ce-work`를 사용한다.
- 검증한 작업에서 잘못된 전제나 재발 가능한 결함이 밝혀지면 마무리 시점에 `ce-compound mode:non-interactive`로 교훈을 남긴다. `docs/solutions/`는 관련 해결 사례를 찾는 곳이고 `docs/plans/`는 CE 계획의 기본 경로다. 기존 교훈의 점검은 `ce-compound refresh`를 쓰며, `ce-compound-refresh`는 기존 이름을 명시한 요청에만 쓴다.
- `ce-bakeoff`, `ce-code-review`, `ce-doc-review`, `ce-explain`, `ce-noslop`, `ce-optimize`, `ce-pov`, `ce-prototype`, `ce-retro`, `ce-simplify-code`, `ce-strategy`, `ce-test-browser`는 관련 요청 또는 이미 시작한 CE 단계에서 필요할 때 사용한다. `ce-work`가 수행한 검토를 반복하지 않는다.
- `ce-worktree`, `ce-commit`, `ce-commit-push-pr`, `ce-babysit-pr`, `ce-resolve-pr-feedback`, `ce-proof`, `ce-handoff`, `ce-riffrec-feedback-analysis`는 요청의 의도와 부수 효과에 대한 권한을 확인한 뒤 사용한다. `lfg`는 구현부터 푸시, PR, CI까지 맡기는 의도가 명확한 경우에만 사용한다.
- `ce-setup`은 초기 도입, 상태 진단, CE 설정 변경에만 사용한다. `ce-dogfood`, `ce-help`, `ce-polish`, `ce-product-pulse`, `ce-promote`, `ce-retune`, `ce-sweep`, `ce-test-xcode`, `wtf`는 Codex 자동 선택이 꺼져 있으므로 사용자가 스킬을 명시적으로 선택했을 때 호출한다.

## 진행 범위

- 계획만 요청했거나 Codex가 Plan Mode이면 현재 모드가 허용하는 계획 작성에서 마친다. 구현 요청은 계획을 세운 뒤 같은 대화에서 실행한다. 주요 제품 결정이나 필수 권한이 남았을 때만 묻고, 이미 승인된 계획의 다음 단계는 바로 진행한다.
- 구현 작업은 기능 브랜치에서 실행해 프로젝트의 검증 및 리뷰를 거쳐 로컬 커밋에서 마친다. 호출한 CE 스킬에 로컬 커밋까지라는 권한 경계를 전달한다. 원격 푸시, PR 생성과 갱신, 병합 및 외부 서비스로의 게시에는 해당 작업을 포함하는 요청이 필요하다.
- 가벼운 일반 질문은 적합한 스킬이 있을 때만 적용한다. 같은 이름의 여러 스킬이 보이면 네이티브 Compound Engineering 플러그인의 항목을 선택한다. 해당 스킬이 없거나 읽기에 실패하면 그 사실을 알리고 현재 권한으로 가능한 부분을 진행한다.

## 스킬 사용 표시

- 요청에서 실제로 시작하는 단계의 첫 사용자 표시를 `계획 · 사용 스킬 ce-plan` 또는 `실행 · 사용 스킬 ce-work`처럼 쓴다. 이미 시작한 단계에서 스킬을 추가로 사용하면 로드가 확인된 뒤 같은 형식으로 그 이름을 덧붙인다.
- 스킬을 사용하지 않는 단계는 `계획 · 스킬 없음`, `실행 · 스킬 없음`, 또는 `응답 · 스킬 없음`으로 표시한다. 사용할 의도와 실제 사용을 구분하고, 로드에 실패하면 스킬 이름과 실패를 표시한다. 단계가 둘이면 각각 표시한다. 사용자가 스킬 이름을 입력할 필요는 없다.

# 조사 기록

- 조사나 테스트를 시작하기 전에 [날리지팩토리의 기존 근거 찾기](knowledge_factory/README.md#기존-근거-찾기)를 따른다. 현재 질문에서 찾을 표현을 뽑고, 관련 조사 기록과 CE 산출물의 원문을 확인한다.
- 훅이 제공한 세션 ID와 기록 경로가 있을 때, 조사 시작 전에 `python -m knowledge_factory.hooks start --session <ID> --transcript <경로> --question '<현재 조사 질문>'`으로 구간을 열고 단계가 끝나면 `python -m knowledge_factory.hooks end --session <ID> --transcript <경로>`로 기록한다. 경로를 사용할 수 없거나 기록이 실패하면 사용자에게 알린다.
- 조사 구간을 닫기 전에 확인한 결과, 출처, 테스트 환경, 비교·중단 이유를 대화에 간결하게 남긴다.
- 조사나 테스트를 마치면 [날리지팩토리의 결과 갱신과 교훈 전달](knowledge_factory/README.md#결과-갱신과-교훈-전달)을 따른다. 같은 질문과 비교 가능한 환경에서 결론이 바뀌면 기존 이력을 보존하고, 재사용할 값이 있는 검증된 교훈은 근거와 함께 `ce-compound mode:non-interactive`에 전달한다.
