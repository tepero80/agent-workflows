# 다른 저장소에 적용할 때 확인할 것

## 같은 버전으로 재현하기

1. agent-workflows와 소비 Git 저장소를 나란히 둔다. 기준본에서 `git rev-parse HEAD`로 커밋을 기록한다. 배포할 본문은 그 커밋의 공통 구간이다.
2. 소비 저장소에 `preview`를 실행하고 Git 상태가 그대로인지 확인한다. `apply`와 `status`를 실행한 뒤 `apply`를 한 번 더 실행한다. 두 번째 결과는 `current`여야 한다.
3. 소비 저장소의 고유 지침과 기존 YAML을 대조한다. 프로젝트 승인 절차대로 도입 파일을 Git에 보관한 후 새 clone에서도 같은 기준본의 `status`를 실행한다.
4. 두 버전을 시험할 때는 임시 소비 저장소에 이전 버전을 적용하고, 새 버전으로 갱신한 뒤 이전 버전으로 복귀한다. 각 단계에서 구간 밖의 제품 지침이 남는지 확인한다. 자동 시험은 서로 다른 두 소스 커밋을 만들어 이 과정을 실행한다.
5. 실제 CE 확인은 새 Codex 채팅에서 한다. 채팅에 노출된 `ce-setup`, `ce-plan`, `ce-work`, `ce-noslop`, `ce-compound`, `ce-retro`를 확인한다. 파일 진단과 플러그인 캐시만으로 로드 성공을 판정하지 않는다.

### 충돌 해결

`status`의 종료 코드 0은 기준본과 일치, 1은 적용할 변경 있음, 2는 충돌·오류다. 기존 관리 구간이나 버전 파일이 사라졌다면 해당 프로젝트의 마지막 채택 커밋과 비교한다. 개인 YAML·회고 원장은 각 기기에 둔다. 프로젝트가 원래 이 파일을 추적 중이면 별도 안내가 출력된다. 파일을 추적 해제할지는 프로젝트에서 결정한다.

동시 적용은 소비 저장소의 `.agent-workflows.applying` 디렉터리로 막는다. 쓰기 오류가 나면 이번 실행이 기록한 내용과 일치하는 파일을 복원한다. 다른 편집기가 그사이에 저장한 내용은 보존하고 사람이 확인할 경로를 표시한다. 프로세스 강제 종료나 전원 중단 뒤 잠금이 남았다면 실행 중인 도입 작업이 없는지 확인하고, Git과 마지막 채택 커밋을 대조해 부분 적용 파일을 먼저 정리한다. 남은 빈 잠금 디렉터리를 제거한 뒤 `preview`부터 재시도한다.

## 2026-12-09 검증 기록

| 실험 | 관측 결과 |
|---|---|
| 실제 제품 지침 이식 | NewIdeas `44ee046`과 Meetily `31a0b5f`의 추적된 AGENTS·ignore·팀 YAML(있는 경우)을 일회용 저장소에 복제했다. 두 곳 모두 미리보기 쓰기 0, 기존 AGENTS 본문 보존, 두 번째 적용 변경 0, status current였다. NewIdeas의 팀 YAML은 바이트가 일치했고, 팀 파일이 없는 Meetily에는 새 파일이 생겼다. |
| 회귀 검사 민감도 | 일회용 배포 도구에서 기존 YAML을 팀 기본값으로 덮어쓰게 바꾸자 NewIdeas형 입력의 `ideate_output: md`가 사라져 시험이 실패했다. 정상 도구에서는 같은 검사가 통과했다. |
| 동일 저장소 내 학습과 회고 | 독립 세션의 명령 선택과 실제 테스트 수, 같은 결함을 다시 넣은 결과를 별도로 기록했다. [비교 조건과 결과](learning-reuse.md) |
| 로컬 Codex | Codex CLI 0.163.0의 새 세션에서 필수 스킬 6개가 실제 목록에 표시됐다. |
| Codex Cloud | 데스크톱 인벤토리의 저장 환경 `ce`는 이 저장소 ID와 연결되어 있었다. 같은 기기의 Cloud CLI는 이름과 정확한 환경 ID 모두에서 `no cloud environments are available for this workspace`를 반환해 새 작업을 시작하지 못했다. Cloud에서의 6개 스킬 로드는 미확인이다. |
| Windows와 Linux 재검사 | PR과 main에 푸시할 때 `Distribution (windows-latest)`, `Distribution (ubuntu-latest)`가 같은 시험을 실행한다. 결과와 소스 커밋은 실행 기록에서 확인한다. [워크플로 실행 기록](https://github.com/tepero80/agent-workflows/actions/workflows/workflow-distribution.yml) |

로컬에서 전체 배포 시험을 실행하려면 기준본 루트에서 `python -m unittest discover -s tests -v`를 사용한다. 설치·복귀 시험은 임시 Git 저장소에서 실행하며 외부 저장소에 푸시하지 않는다. [시험 코드](../../tests/test_workflow_distribution.py)
