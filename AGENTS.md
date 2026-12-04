# 개발 흐름

- 요청에 맞는 네이티브 Compound Engineering(CE) 스킬을 사용한다. 선택한 단계의 `SKILL.md`와 필수 참조를 읽고 공식 질문·검토·인계를 따른다. 해당 스킬이 없는 일반 질문은 바로 답한다.
- 명시 선택 전용 스킬은 사용자가 스킬 이름을 직접 지정하거나 선택했을 때만 읽고 실행한다. 사용자 흐름을 두루 살펴 발견한 문제까지 고치는 일(`ce-dogfood`), 스킬의 모델 적응과 A/B 검증(`ce-retune`)처럼 그 범위의 자연어 요청에는 승인 범위의 기본 도구를 쓰거나 명시 선택을 안내한다. 다른 CE 워크플로우로 확대하지 않는다.
- 무엇을 만들지 열려 있으면 `ce-ideate`를 쓴다. 기능의 대상, 사용 방식, 권한, 범위나 필요성이 미정이면 `ce-brainstorm`으로 시작한다. 진행 중인 작업에서 미정이라고 알려온 경우도 여기에 해당한다. 저장소에서 확인할 수 없는 제품 결정은 하나씩 묻고 답을 기다린다. 조작감이나 시각적 인상을 직접 체험할 일회용 시제품 요청은 `ce-prototype`으로 시작한다.
- 구현 계획을 요청하거나, 아직 계획이 없는 구현이 여러 파일에 걸치거나 설계 결정을 포함하면 구현 전에 `ce-plan`을 호출한다. 구현 요청에서 대상 파일과 변경 내용이 이미 정해졌고 인증·결제·마이그레이션·외부 계약 같은 위험 영역을 건드리지 않으면 계획을 생략할 수 있다. 구현 위치, 오류 처리 관례, 검증 방법은 계획 단계에서 저장소를 확인해 정한다. 계획만 요청했거나 Plan Mode이면 계획에서 마친다.
- 승인된 계획의 실행과 코드 작성·변경은 `ce-work`로 진행한다. 대상 파일까지 정해진 오탈자 수정이나 이름 변경처럼 동작에 영향이 없는 기계적 변경은 직접 처리한다.
- 일반 코딩 세션에서도 하나의 구현 단위를 마치면 리뷰 전에 `ce-simplify-code`를 한 번 호출한다. 문서만 바뀌었거나 변경이 기계적이면 생략한다. `ce-work`, `ce-debug`, `lfg`가 구현을 맡은 경우에는 각 스킬의 단순화 조건을 따르고 같은 변경에 중복 실행하지 않는다.
- 실패한 동작의 원인을 찾아야 하면 `ce-debug`로 시작한다. 진단만 요청했으면 원인 설명에서 마친다.
- 일반 구현은 기능 브랜치에서 검증·리뷰하고, 게시 요청이 없으면 로컬 커밋에서 마친다. 푸시만 요청하면 원격과 브랜치를 확인해 Git 푸시를 한다. PR 작업은 해당 요청에서 `ce-commit-push-pr`를 쓰며 병합과 외부 게시에는 해당 작업에 대한 요청이 필요하다.
- 게시 전에 결과를 먼저 보고 싶다고 하면 `lfg`를 생략하고 로컬 검토 단계에서 멈춘다. 사용자가 변경의 구현과 새 PR 게시를 함께 맡기면 `lfg`를 호출한다. 에이전트가 제안한 구현과 새 PR 게시에 사용자가 동의한 경우도 포함한다. 열린 PR의 브랜치를 갱신할 때는 `ce-commit-push-pr`를 사용한다.
- Write every report, summary, or handoff to the user through the `ce-noslop` skill. This applies when you are the top-level agent writing to the user, not when you are a subagent reporting to its caller. Do not apply it to code, config, verbatim quotes, or text the user asked to post as written.
- 이 저장소는 CE 교훈을 Git으로 관리한다. `ce-work` 단독 실행에서도 검증·리뷰를 마친 뒤 로컬 커밋 전에 아래 기준을 적용한다. 같은 작업에서 이미 처리한 교훈은 다시 처리하지 않는다.
- After a solved, verified problem, automatically invoke the `ce-compound` skill with `mode:non-interactive` at the completion checkpoint when the work corrected a wrong belief about how something behaves: an approach that failed, a review finding that exposed a real defect, or an assumption, document, or first diagnosis that turned out wrong. A naming, style, or preference change does not count. Work that went as first planned does not need it. Do not judge whether the lesson deserves a document: `ce-compound` decides whether it qualifies and what holds it (a test, a lint rule, a coding standard, or a learning), and writes nothing when nothing qualifies. Capture at the checkpoint so what it writes can ship in the PR that produced it, and only where the repository treats captured learnings as tracked, committed knowledge.
- 단계의 첫 안내와 최종 답변 첫 줄에 실제로 읽고 적용한 스킬 이름 또는 `스킬 없음`을 표시한다. 최종 첫 줄은 `응답 · 사용 스킬 <이름>` 또는 `응답 · 스킬 없음`으로 쓰고, 둘 이상이면 CE 외 스킬도 포함해 쉼표로 구분한다. 진행 중 추가 사용이나 읽기 실패도 해당 시점에 알린다.

## Codex Cloud에서 CE 사용

- Cloud 작업은 `tepero80/ce` 체크아웃의 루트 `AGENTS.md`를 기준으로 시작한다. CE 스킬은 현재 세션의 스킬 목록에서 찾고, 거기에 표시된 경로에서 `SKILL.md`와 필수 참조를 읽는다.
- Cloud 환경을 새로 구성할 때는 공식 `EveryInc/compound-engineering-plugin` 마켓플레이스의 `compound-engineering-v3.39.0`을 기준으로 `compound-engineering@compound-engineering-plugin`을 설치한다. 환경을 게시한 뒤 새 Cloud 채팅에서 `ce-setup`, `ce-plan`, `ce-work`, `ce-noslop`이 보이는지 확인한다.
- 요청에 필요한 CE 스킬이 보이지 않으면 누락된 이름을 알린다. 환경 설정에서 설치 상태를 확인하고, 새 채팅에서 스킬이 로드된 뒤 해당 단계를 진행한다.
