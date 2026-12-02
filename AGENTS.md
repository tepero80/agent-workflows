# 개발 흐름

일반 문장으로 들어온 요청을 설치된 Compound Engineering(CE) v3.39.0 스킬에 연결한다. 시작 스킬을 고르면 Codex 카탈로그에 등록된 실제 `SKILL.md`와 현재 단계의 필수 참조를 읽어 실행한다. 질문, 검토, 프로토타입, 다음 스킬 선택은 해당 스킬의 공식 절차와 인계를 따른다.

## 작업에 맞는 스킬

- 조작감, 전환, 시각적 인상처럼 직접 체험해야 판단할 수 있는 부분의 일회용 시제품을 요청하면 `ce-prototype`에서 시작해 확인할 대상과 범위를 정한다.
- 만들 기능이 이미 정해졌다면 먼저 그 기능의 제품 결정을 확인한다. 사용자 경험, 대상, 권한, 포함 범위, 첫 버전의 필수 기능이 열려 있으면 `ce-brainstorm`으로 시작한다. 기능의 필요성과 범위를 함께 판단해 달라는 요청이나 진행 중인 작업에서 이 결정이 미정이라고 알려온 경우도 해당한다. 저장소에서 확인할 수 있는 사실을 먼저 읽고, 남은 제품 결정은 한 번에 하나씩 묻고 답을 기다린다. 어떤 기능을 고를지 자체가 열려 있을 때 `ce-ideate`로 후보를 탐색하고, 선택한 후보를 `ce-brainstorm`으로 넘긴다.
- 구현 계획을 요청하거나, 아직 계획이 없는 구현이 여러 파일에 걸치거나 설계 결정을 포함하면 구현 전에 `ce-plan`을 호출한다. 구현 요청에서 대상 파일과 변경 내용이 이미 정해졌고 인증·결제·마이그레이션·외부 계약 같은 위험 영역을 건드리지 않으면 계획을 생략할 수 있다. 구현 위치, 오류 처리 관례, 검증 방법은 계획 단계에서 저장소를 확인해 정한다. 계획만 요청했거나 Plan Mode이면 계획에서 마친다.
- 승인된 계획의 실행과 코드 작성·변경은 `ce-work`로 진행한다. 대상 파일까지 정해진 오탈자 수정이나 이름 변경처럼 동작에 영향이 없는 기계적 변경은 직접 처리한다.
- 일반 코딩 세션에서도 하나의 구현 단위를 마치면 리뷰 전에 `ce-simplify-code`를 한 번 호출한다. 문서만 바뀌었거나 변경이 기계적이면 생략한다. `ce-work`, `ce-debug`, `lfg`가 구현을 맡은 경우에는 각 스킬의 단순화 조건을 따르고 같은 변경에 중복 실행하지 않는다.
- 실패한 테스트나 회귀를 재현하거나 실제 결과와 기대값의 차이를 확인하는 요청은 `ce-debug`에서 시작한다. 진단만 요청했으면 원인 설명에서 마친다.
- 이 저장소는 CE 교훈을 Git으로 관리한다. `ce-work` 단독 실행에서도 검증·리뷰를 마친 뒤 로컬 커밋 전에 아래 기준을 적용한다. 같은 작업에서 이미 처리한 교훈은 다시 처리하지 않는다.
- After a solved, verified problem, automatically invoke the `ce-compound` skill with `mode:non-interactive` at the completion checkpoint when the work corrected a wrong belief about how something behaves: an approach that failed, a review finding that exposed a real defect, or an assumption, document, or first diagnosis that turned out wrong. A naming, style, or preference change does not count. Work that went as first planned does not need it. Do not judge whether the lesson deserves a document: `ce-compound` decides whether it qualifies and what holds it (a test, a lint rule, a coding standard, or a learning), and writes nothing when nothing qualifies. Capture at the checkpoint so what it writes can ship in the PR that produced it, and only where the repository treats captured learnings as tracked, committed knowledge.
- `docs/solutions/`는 관련 해결 사례를 찾는 곳이고 `docs/plans/`는 CE 계획의 기본 경로다. 기존 교훈의 점검은 `ce-compound refresh`를 쓰며, `ce-compound-refresh`는 기존 이름을 명시한 요청에만 쓴다.
- `ce-bakeoff`, `ce-code-review`, `ce-doc-review`, `ce-explain`, `ce-optimize`, `ce-pov`, `ce-prototype`, `ce-retro`, `ce-strategy`, `ce-test-browser`는 관련 요청 또는 이미 시작한 CE 단계에서 필요할 때 사용한다. `ce-work`가 수행한 검토를 반복하지 않는다.
- 기존 코드의 동작과 근거를 설명할 때는 `ce-explain`을 사용한다. 같은 제약으로 비교할 대안을 새로 설계하는 요청은 `ce-bakeoff`, 이미 제시된 설계나 외부 제품의 채택 판단은 `ce-pov`를 사용한다. 구체적인 안을 찾지 못한 경우 해당 스킬에서 필요한 입력을 확인한다.
- `ce-worktree`, `ce-commit`, `ce-commit-push-pr`, `ce-babysit-pr`, `ce-resolve-pr-feedback`, `ce-proof`, `ce-handoff`, `ce-riffrec-feedback-analysis`는 요청의 의도와 부수 효과에 대한 권한을 확인한 뒤 사용한다.
- 게시 전에 결과를 먼저 보고 싶다고 하면 `lfg`를 생략하고 로컬 검토 단계에서 멈춘다. 사용자가 변경의 구현과 새 PR 게시를 함께 맡기면 `lfg`를 호출한다. 에이전트가 제안한 구현과 새 PR 게시에 사용자가 동의한 경우도 포함한다. 열린 PR의 브랜치를 갱신할 때는 `ce-commit-push-pr`를 사용한다.
- Write every report, summary, or handoff to the user through the `ce-noslop` skill. This applies when you are the top-level agent writing to the user, not when you are a subagent reporting to its caller. Do not apply it to code, config, verbatim quotes, or text the user asked to post as written.
- 현재 커밋을 원격에 올리기만 하는 요청은 원격과 대상 브랜치를 확인한 뒤 Git 푸시로 처리한다. `ce-commit-push-pr`는 PR 생성·갱신·설명 작성처럼 PR 작업이 요청 범위에 들어 있을 때 사용한다.
- 명시 선택 전용 작업의 자연어 요청에는 승인된 범위 안에서 가능한 기본 도구를 사용하거나 해당 스킬의 명시 선택을 안내한다. 기존 스킬을 새 모델에 맞추고 기존 버전과 A/B 검증하는 일은 `ce-retune` 범위다. 사용자처럼 흐름을 두루 탐색하고 발견한 문제도 고치는 일은 `ce-dogfood` 범위다. `ce-test-browser`는 현재 변경에서 영향받은 화면이나 흐름의 브라우저 검증을 요청할 때 사용한다. 명시 선택 전용 작업을 다른 CE 워크플로우로 확대하지 않는다.
- `ce-setup`은 초기 도입, 설치·도구·설정 상태 진단, CE 설정 변경에만 사용한다. CE의 다음 단계나 사용할 스킬을 묻는 일반 질문에는 현재 맥락을 바탕으로 안내한다. `ce-dogfood`, `ce-help`, `ce-polish`, `ce-product-pulse`, `ce-promote`, `ce-retune`, `ce-sweep`, `ce-test-xcode`, `wtf`는 Codex 자동 선택이 꺼져 있으므로 사용자가 스킬을 명시적으로 선택했을 때 호출한다.

## 진행 범위

- 계획만 요청했거나 Codex가 Plan Mode이면 현재 모드가 허용하는 계획에서 마친다. 사용자의 답변 또는 선택이 필요한 인계에서는 응답을 기다린다. 다음 CE 단계가 열리면 그 스킬의 `SKILL.md`와 현재 단계의 필수 참조를 읽고, 합의한 결정과 범위를 전달한 다음 첫 질문이나 작업을 진행한다. 구현 요청의 권한은 사용자가 확정하거나 맡긴 범위에 적용한다. 중요한 제품 결정이 열린 작업은 CE의 탐색·질문·계획 인계를 먼저 거친다.
- 구현 작업은 기능 브랜치에서 검증·리뷰한다. 게시 요청이 없으면 호출한 CE 스킬에도 로컬 커밋까지 맡기고 그 단계에서 마친다. 원격 푸시, PR 생성과 갱신, 병합 및 외부 서비스로의 게시에는 해당 작업을 포함하는 요청이 필요하다.
- 가벼운 일반 질문은 적합한 스킬이 있을 때만 적용한다. 같은 이름의 여러 스킬이 보이면 네이티브 Compound Engineering 플러그인의 항목을 선택한다. 해당 스킬이 없거나 읽기에 실패하면 그 사실을 알리고 현재 권한으로 가능한 부분을 진행한다.

## 스킬 사용 표시

- 최종 답변의 첫 줄에는 항상 `응답 · 사용 스킬 <이름>` 또는 `응답 · 스킬 없음`을 표시한다. 짧은 답변, 설명, 계획만 요청한 경우에도 적용하며 진행 메시지에 표시했어도 최종 답변에 다시 적는다.
- 답변을 보내기 직전에 이번 요청에서 실제로 읽고 적용한 스킬과 첫 줄을 대조한다. 여러 스킬을 사용했다면 쉼표로 모두 적고, CE 외 스킬도 포함한다.
- 요청에서 실제로 시작하는 단계의 첫 사용자 표시를 `계획 · 사용 스킬 ce-plan` 또는 `실행 · 사용 스킬 ce-work`처럼 쓴다. 이미 시작한 단계에서 스킬을 추가로 사용하면 로드가 확인된 뒤 같은 형식으로 그 이름을 덧붙인다.
- 스킬을 사용하지 않는 단계는 `계획 · 스킬 없음`, `실행 · 스킬 없음`, 또는 `응답 · 스킬 없음`으로 표시한다. 사용할 의도와 실제 사용을 구분하고, 로드에 실패하면 스킬 이름과 실패를 표시한다. 단계가 둘이면 각각 표시한다. 사용자가 스킬 이름을 입력할 필요는 없다.
