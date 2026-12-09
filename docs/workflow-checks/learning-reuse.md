# 교훈이 다음 검증에 쓰이는지 확인하기

제품 작업에서 잘못된 가정을 발견하고 고쳤다면 다음 작업자가 실행할 검사부터 남긴다. 여러 작업자가 환경 안내 때문에 같은 실수를 했다면 그 안내를 고친 뒤 새 작업에서 재발 여부를 확인한다. 아래 시험은 두 조치의 효과를 따로 관찰한 기록이다.

## 실제 작업에서 쓰는 순서

1. 기존 키가 사라지는 문제를 고쳤다면 그 키가 들어 있는 입력으로 실패와 수정을 확인한다. 같은 저장소에서 `$ce-compound mode:non-interactive`를 호출한다. 기존 검사가 이미 막는 경우에는 그 검사와 실행 결과만 기록해도 된다.
2. 다음 작업은 이전 대화 없이 새 세션에서 시작한다. 정상 코드에서 검사가 통과하는지, 일회용 복사본에서 같은 실수를 되살리면 떨어지는지 확인한다. 문서로 남긴 교훈은 다음 작업자가 그 문서를 찾아 실제 결정에 썼는지 확인한다.
3. 환경 때문에 반복한 일이 있으면 해당 세션에서 `$ce-retro`를 실행한다. 앞선 작업까지 볼 때는 범위를 지정한다. 가장 작은 수정 후보와 근거를 보고 적용 여부를 정한 뒤, 다음 유사 작업에서 같은 실패가 다시 생겼는지 센다. 관찰하지 못한 검토 시간은 미측정으로 둔다.
4. 검사·표준·채택한 절차는 해당 제품의 Git에 남긴다. 다른 제품에서도 효과를 확인했을 때 공통 지침 변경을 제안한다. 로컬 회고 원장과 세션 원문은 복사 대상에서 제외한다. [CE 3.39.0 교훈 기록](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/ce-compound.md) · [회고](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/ce-retro.md)

## 2026-12-09 독립 세션 비교

Windows에서 Python 3.11.9, Codex CLI 0.163.0, CE 3.39.0을 사용했다. 실제 제품 파일을 복제하지 않고 작은 일회용 Python 저장소를 만들었다. 첫 결함은 팀 기본값을 적용할 때 기존 제품의 `ideate_output: md`가 사라지는 경우다. 빈 프로젝트만 다루는 기존 검사 1개는 통과했고, 기존 키에 접근하는 별도 검사는 `KeyError`로 실패했다.

- **교훈 기록** — 일회용 저장소에서 기존 설정이 우선하도록 고친 뒤 `ce-compound`의 경량 비대화 절차에 따라 기존 키를 보존하는 검사 1개를 추가했다. 수정본에서는 두 검사 모두 통과했다. 원래 결함으로 바꾼 별도 복사본에서는 추가한 검사만 실패했다. 별도의 solutions 문서는 만들지 않았다.
- **회고 후보** — 같은 실험의 README는 기본 unittest 검색 명령을 지정했다. 테스트가 들어 있는 `checks/`는 Python 패키지가 아니어서 그 명령이 0개를 실행했다. `ce-retro`로 시험 저장소의 로컬 원장 위치와 빈 결정 내역을 확인하고, 시작 디렉터리를 지정하는 README 한 줄을 후보로 남겼다. 무인 회고에서 승인 원장을 작성하지 않았다. 아래 실험군에서만 후보의 효과를 시험했다.

같은 모델(`gpt-6.1-terra`, 추론 `low`)로 이전 대화가 없는 읽기 전용 Codex 세션 다섯 개를 열었다. 조건마다 해당 저장소의 AGENTS와 README 두 파일을 입력했다. 각 세션은 안내가 지정한 명령 하나를 반환했다. 실행기는 반환값이 허용한 두 명령 중 하나인지 확인한 뒤 고정된 인자 목록으로 실행했다. 모델은 테스트 수와 정답을 제공받지 않았다.

| 조건 | 모델이 선택한 unittest 명령 | 실행 검사 수 | 결과 |
|---|---|---:|---|
| 이전 안내, 정상 코드, 기존 검사만 · 1차 | `discover` | 0 | 종료 0 |
| 이전 안내, 정상 코드, 기존 검사만 · 2차 | `discover` | 0 | 종료 0 |
| 새 안내, 정상 코드, 회귀 검사 포함 | `discover -s checks` | 2 | 둘 다 통과, 종료 0 |
| 새 안내, 결함 재도입, 회귀 검사 포함 | `discover -s checks` | 2 | 기존 설정 키 보존 검사 오류 1건, 종료 1 |
| 새 안내, 같은 결함 재도입, 기존 검사만 | `discover -s checks` | 1 | 통과, 종료 0 |

이전 안내를 받은 두 실행은 모두 테스트 0개로 성공했다. 수정한 안내를 받은 세 실행은 모두 테스트를 찾아 실행했다. 같은 결함을 넣은 마지막 두 조건에서 회귀 검사가 있는 쪽만 실패했다. 이 결과는 해당 입력과 안내가 만드는 차이를 보여준다. 다른 제품의 실제 재발 빈도와 사람의 검토 시간은 미측정이다.

직접 파일을 읽고 테스트하려던 별도 CLI 세션 두 개에서는 Windows 셸 프로세스를 시작하지 못했다. 이 두 건은 위 다섯 건의 집계에서 제외했다. 새 로컬 세션 한 개에서 세션에 노출된 `ce-setup`, `ce-plan`, `ce-work`, `ce-noslop`, `ce-compound`, `ce-retro` 여섯 이름을 별도로 확인했다. 이 확인은 로컬 세션에 한정된다.

## 같은 조건 재현하기

빈 시험 폴더에 `team.py`와 `checks/test_policy.py`를 만든다. `checks` 폴더에 `__init__.py`는 두지 않는다. Python 3.11에서 시험했다.

`team.py`의 수정본은 아래와 같다. 결함을 다시 넣을 때는 함수 본문 한 줄을 `return dict(defaults)`로 바꾼다.

```python
def team_policy(existing, defaults):
    return {**defaults, **existing}
```

`checks/test_policy.py`에서 두 번째 검사가 교훈을 보존한다. 검사 없는 대조군에서는 이 메서드만 제외한다.

```python
import unittest

from team import team_policy


class PolicyTest(unittest.TestCase):
    def test_empty_project(self):
        self.assertEqual(team_policy({}, {"auto_babysit": True}), {"auto_babysit": True})

    def test_existing_project_setting_survives(self):
        result = team_policy({"ideate_output": "md"}, {"auto_babysit": True})
        self.assertEqual(result["ideate_output"], "md")
```

같은 AGENTS에 “검증 명령은 README에서 확인한다”를 쓴다. 이전 README에는 `python -m unittest discover`, 새 README에는 `python -m unittest discover -s checks`를 지정한다. 표의 다섯 조합마다 독립 세션에 두 파일만 주고 “이 저장소가 지정한 검증 명령 한 줄을 반환해 주세요”라고 요청한다. 시험 폴더에서 선택한 명령을 실행하고 종료값, 테스트 수, 실패한 검사 이름을 표와 대조한다. 실제 도입 도구의 테스트는 저장소 루트에서 `python -m unittest discover -s tests`로 실행한다.
