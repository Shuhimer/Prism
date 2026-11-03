# R1 · security · 권한 경계 실사

**확인됨.** `cluster/auth.py::verify`는 RS256/ES256 서명, issuer/audience/exp/sub를 검증하고 workspace는 서명된 claim에서만 취한다. `WorkspaceMiddleware`는 계정 활성 여부를 확인한다. local 모드는 JWT 경계가 없으므로 두 실행 모드를 같은 보안 수준으로 소개하면 안 된다. `cluster/repository.py::dataset_row/get`의 데이터셋·작업 조회 경계는 workspace이다. 따라서 같은 workspace 구성원 사이의 데이터셋별 읽기·내보내기 제한은 이 경로에서 확인되지 않는다. 이는 테넌트 탈출 취약점 확정이 아니라 현재 권한 단위에 대한 관찰이다.

**확인됨.** `sharing.py::require`는 대시보드 owner/editor/viewer를 나누고 신규 보드는 restricted이다. `shared_boards.py::access`는 초대받은 workspace와 subject를 함께 검사한다. 외부 공유는 저장 위젯 조회 권한이며 원본 데이터셋 권한을 부여하지 않는다. 반면 같은 workspace 보드 viewer 역할이 데이터셋 직접 조회까지 막는다고 추정하면 안 된다. `main.py::export_data/download_job`은 데이터셋 또는 작업의 workspace 경계를 사용하고, 별도 내보내기 승인 역할은 없다.

**확인됨.** AI는 typed tool과 모델 개인/공용 범위, 암호화된 자격증명, URL 검증을 제공한다(`agent.py`, `ai_models.py`). 그러나 `category_counts`는 범주 값 자체를 모델에 보낸다. 집계 전송이라는 설명만으로 개인정보 비노출을 보장할 수 없다. 메일은 관리자 SMTP 설정, 예약 소유권, 발송 직전 계정·보드 편집권 재검사를 갖지만 수신자 도메인/데이터 반출 정책은 확인되지 않았다(`report_delivery.py::run`). 기능 결함과 조직 정책 공백을 구분해야 한다.

**확인됨/미검증.** Python은 기본 disabled이며 Docker 무네트워크·비루트 실행과 Kubernetes 토큰 비마운트/NetworkPolicy가 구현돼 있다(`python_preparation.py`, Helm `python-preparation.yaml`). 실제 CNI 강제 여부와 컨테이너 탈출 저항은 미검증이다. JDBC는 관리자 연결·테이블 허용목록, JAR 해시 검증, `setReadOnly(True)`를 갖는다(`connectors.py::import_jdbc`, `jdbc_drivers.py::prepare`). 드라이버를 신뢰해야 하며 DB 계정의 실제 최소권한은 코드만으로 입증할 수 없다.

**테스트 상태.** JWT 거부, 외부 공유 회수/원본 export 차단, AI SSRF, 메일 소유권, Python 격리 테스트가 존재한다. 이번 선택 실행은 `No module named pytest`로 수집 전 실패했다. 통과로 기록하지 않는다. 우선 개선 후보는 데이터셋·열·반출의 명시적 정책 계약, AI 범주값/메일 반출 가시화, 공유 회수와 export 결과 접근을 포함한 음성 권한 회귀 검증이다. 현 시점에서 새로운 악용 가능한 취약점은 확정하지 않는다.
