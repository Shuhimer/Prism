# 웹 기반 데이터 시각화·분석 서비스

React + TypeScript 프런트엔드와 FastAPI + pandas API를 연결한 **로컬 개발용 시작 프로젝트**입니다. CSV 업로드, 데이터 구조·결측값 확인, 전체 행의 기초 통계, 처음 100행의 선 차트를 제공합니다.

## 환경

- Python 3.12 이상
- Node.js 22 이상, npm
- CSV: UTF-8 또는 UTF-8 BOM, 첫 행은 헤더

## 설치

프로젝트 루트에서 실행합니다. 현재 작업 환경에는 설치를 진행했으며, 다른 환경에서는 아래 명령으로 준비합니다.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.lock
python -m pip install --no-deps -e ./backend
cd frontend
npm ci
```

Windows에서는 가상 환경 활성화에 `.venv\Scripts\Activate.ps1`을 사용합니다.

## 실행

터미널 1: 프로젝트 루트에서 API를 시작합니다.

```bash
source .venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

터미널 2: 프런트엔드를 시작합니다.

```bash
cd frontend
npm run dev
```

- 웹: http://localhost:5173
- API 문서: http://127.0.0.1:8000/docs
- 상태 확인: `GET /api/health`
- 분석: `POST /api/analyze`, multipart의 `file` 필드
- Vite 개발 서버가 `/api`를 FastAPI로 전달합니다. 별도의 CORS 설정은 필요하지 않습니다.

웹에서 `data/sample.csv`를 선택하고 **데이터 분석**을 누르면 6행, 수치형 2열이 표시됩니다. revenue 평균은 약 1,606,666.67, orders 평균은 약 155.83입니다.

## 구조

```text
backend/app/main.py        업로드·분석 API
backend/tests/test_api.py  API 동작 및 오류 검증
backend/pyproject.toml     Python 패키지·개발 의존성
backend/requirements-dev.lock  검증 환경의 Python 버전 고정 목록
frontend/src/             React 화면·스타일
frontend/vite.config.ts   개발 API 프록시
frontend/package-lock.json  프런트엔드 의존성 잠금
data/sample.csv           샘플 데이터
```

## 검증

프로젝트 루트에서:

```bash
.venv/bin/python -m pytest backend/tests -q
cd frontend
npm run build
```

## 현재 범위와 다음 구현 단계

업로드 파일은 영구 저장하지 않고 분석 후 닫습니다. multipart 처리 중 프레임워크가 임시 파일을 사용할 수 있습니다. 파일 내용은 최대 5 MiB, 데이터는 50,000행·100열로 제한합니다. 숫자 열의 평균·최솟값·최댓값은 전체 행에서 계산하고 NaN과 무한대는 제외합니다. 차트와 표는 처음 100행만 사용합니다. 날짜형 변환, 행 필터, 집계, 사용자별 데이터 보관은 아직 구현하지 않았습니다.

1. 실제 데이터 형식과 분석 지표 확정: 날짜, 범주, 단위, 결측값 처리 규칙.
2. 분석 기능 확장: 필터·정렬·그룹 집계, 차트 종류와 축 선택.
3. 저장 기능: PostgreSQL 메타데이터와 파일 저장소, 데이터셋 접근 권한.
4. 서비스 운영 준비: 인증, 업로드 요청 자체의 크기 제한, 요청 제한, 작업 큐, 로그와 모니터링.
5. 배포: React 정적 파일과 FastAPI 호스팅, HTTPS와 `/api` 리버스 프록시. `npm run preview`는 빌드 결과 확인용이며 API 프록시를 제공하지 않습니다.

이 프로젝트는 공개 배포하지 않았습니다. 인증·영구 저장·운영 구성이 없는 개발용 예제입니다. Python 잠금 목록은 Python 3.12 Linux 환경을 기준으로 생성되므로 다른 운영체제에서는 `python -m pip install -e './backend[dev]'`로 직접 의존성을 해결할 수 있습니다.
