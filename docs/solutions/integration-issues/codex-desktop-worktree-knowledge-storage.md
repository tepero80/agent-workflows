---
title: "Codex Desktop 작업 트리의 조사 기록 저장 권한"
date: 2026-12-02
category: integration-issues
module: Knowledge Factory
problem_type: integration_issue
component: development_workflow
symptoms:
  - "연결 작업 트리에서 조사를 닫을 때 Git 공용 경로 쓰기가 WinError 5로 실패한다."
root_cause: missing_permission
resolution_type: code_fix
severity: high
tags: [codex-desktop, git-worktree, knowledge-factory]
---

# Codex Desktop 작업 트리의 조사 기록 저장 권한

Windows Codex Desktop에서 연결 Git 작업 트리의 조사 시작은 성공했지만, 종료 명령은 원본 체크아웃의 `.git/knowledge-factory`에 쓰는 단계에서 `[WinError 5]`를 반환했다. 같은 저장소인지 판별하는 Git 경로를 얻어도 Desktop 명령에서 그 경로에 쓸 수 있는지는 별도로 확인해야 한다.

## 해결

Git 공용 디렉터리로 저장소의 범위를 정하고 쓰기 가능 여부를 임시 파일 생성 한 번으로 확인한다. Windows의 `tempfile`은 디렉터리가 쓰기 가능하다고 보고되는데 파일 생성이 거부되면 같은 위치에서 반복 시도할 수 있다. 공용 경로에 쓸 수 없는 작업 트리는 자체 `.context/compound-engineering/knowledge-factory`에 저장한다. Git 공용 경로가 일치하는 연결 작업 트리의 기록만 조회하고, 가장 최근의 동일 기록은 변경 이력으로 판별한다.

체크포인트 처리 잠금은 체크포인트가 기록된 위치에 둔다. 앞선 체크포인트에 접근할 수 없는 처리기는 같은 조사의 뒤쪽 항목을 먼저 완료하지 않는다. 로컬에만 저장한 기록은 해당 작업 트리를 제거하기 전에 보존해야 한다.

## 검증

실제 Desktop 세션에서 권한 오류를 관찰했다. 쓰기 제한을 재현한 두 작업 트리 테스트는 기록 조회 및 이력 갱신을 확인한다. 공용 경로와 작업 트리에 체크포인트가 나뉘는 시험은 순서와 최종 상태를 확인한다. [작업 트리 회귀 테스트](../../../tests/test_store.py), [체크포인트 처리 회귀 테스트](../../../tests/test_queue.py).
