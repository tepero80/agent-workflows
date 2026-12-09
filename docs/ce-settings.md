# 이 저장소가 배포하는 CE 설정

기준 플러그인은 Compound Engineering 3.39.0이다. 새 프로젝트에는 아래 여섯 값을 담은 팀 파일을 만든다. 이미 팀 파일이 있으면 프로젝트가 사용하던 값을 유지한다. 도입자가 바꾸고 싶은 항목만 `.compound-engineering/config.yaml`에 반영한다. [공통값](../.compound-engineering/config.yaml) · [공식 예제 전체](../.compound-engineering/config.example.yaml)

| 키 | 공통값 | CE 기본값 | 이 값을 쓸 때 |
|---|---|---|---|
| `plan_skip_scoping_confirm` | `true` | false | 계획의 통상적인 범위 재확인을 생략한다. 범위와 권한에 새 결정이 필요하면 묻는다. |
| `cross_model_review_mode` | `off` | auto | 자동 외부 모델 리뷰를 끈다. 같은 환경의 코드·문서 리뷰는 계속 사용한다. |
| `work_engine_mode` | `off` | off | 외부 구현 엔진을 기본 경로에서 제외한다. |
| `auto_babysit` | `true` | true | 열린 PR을 감시하는 후속 작업에 토큰이 들 수 있다. PR을 열 권한은 프로젝트 지침에서 확인한다. |
| `pr_teaching_section` | `true` | true | 설명할 새 개념이 있으면 PR에 담는다. |
| `pr_teaching_archive` | `true` | false | 전체 PR 작업에서 개념 설명을 보관한다. 해결한 결함의 재발 방지는 테스트·표준·교훈 문서로 처리한다. |

## 프로젝트가 선택할 항목

| 용도 | 적용 방법 |
|---|---|
| 문서 위치와 형식 | `docs_root`는 팀 파일에만 쓴다. 기본값은 `docs`다. 루트 자체, Git 메타데이터, 저장소 밖 경로는 사용할 수 없다. `plan_output`, `brainstorm_output`, `ideate_output`은 프로젝트별로 정한다. |
| 모델·비용 | `plan_model`, `brainstorm_model`, 각 단계의 effort, `review_subagents`, 교차 모델·구현 엔진의 세부 값은 사용할 제공자와 비용을 정한 팀에서 지정한다. |
| 상황별 규칙 | `packs`에 명시한 규칙을 계획·리뷰가 읽는다. Git 소스는 ref를 고정한다. 원격 소스를 못 읽어도 작업이 계속될 수 있으므로 사용자 승인 규칙은 체크아웃의 AGENTS에 둔다. |
| 제품 리포트·피드백·홍보 | Pulse, Sweep, Promote 설정은 실제 데이터 소스, 비용, 외부 서비스의 쓰기 권한을 정한 제품에 둔다. |
| 개인 설정 | 일반 키는 `config.local.yaml` → `config.yaml` → 기본값 순서다. 목록과 맵은 키 전체를 교체한다. `packs`는 팀과 개인 선언을 합친다. 개인 파일과 인증 자료는 공유하지 않는다. |

## 업그레이드할 때

도입 도구의 버전은 agent-workflows 커밋이고 CE 버전은 별도의 플러그인 태그다. 플러그인을 올릴 때 공식 템플릿과 폐기 키 목록을 비교해 예제·설명·시험을 함께 갱신한다. `pr_branding`, `plan_use_fable`, `work_delegate*` 등은 폐기 키다. `ce-setup`은 설정이나 예제를 수정할 수 있고 무인 실행은 PR을 열 수 있다. 현재 설정 확인에는 먼저 도입 도구의 `status`를 쓴다. [공식 설정](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/configuration.md) · [setup](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/ce-setup.md) · [Packs](https://github.com/EveryInc/compound-engineering-plugin/blob/compound-engineering-v3.39.0/docs/guides/packs.md)
