# Python 전처리 노드

[English](preparation-python.md) · 한국어

[워크플로우와 입력·출력 노드](data-preparation.ko.md) · [선택 기능 설치](../install/05-options.ko.md)

## 코드 작성과 결과 반환

Python은 배포 운영자가 별도 실행 이미지를 활성화한 환경에서 제공한다. 앱 서버나 Celery 프로세스 안에서 사용자 Python 코드를 실행하는 fallback은 없다.

코드 편집기 옆에도 실행 범위를 표시한다. Python 코드는 격리 컨테이너에서 실행하며 입력 파일은 읽기 전용이다. 네트워크 접근과 실행 중 패키지 설치는 사용할 수 없다. pandas·Polars 및 추가 라이브러리는 배포 운영자가 실행 이미지에 제공해야 한다.

`df`는 앞 노드 결과(첫 노드이면 원본)의 읽기 전용 Parquet를 참조하는 Polars `LazyFrame`이고, `pl`, `pd`가 제공된다. 최종 결과를 **`result`**에 지정한다. Polars `LazyFrame`/`DataFrame`과 pandas `DataFrame`을 지원한다.

```python
import polars as pl

result = df.with_columns(
    (pl.col("매출") - pl.col("비용")).alias("이익"),
    pl.col("지역").str.strip_chars().str.replace_all("Seoul", "서울", literal=True),
).filter(pl.col("매출") > 0)
```

```python
import pandas as pd

data = pd.read_parquet("/input/source.parquet")
data["이익"] = data["매출"] - data["비용"]
result = data.drop_duplicates()
```

임의 Python 구문과 이미지에 설치된 라이브러리를 사용할 수 있다. 기본 이미지에는 pandas·Polars·PyArrow 및 의존 라이브러리가 포함된다. 패키지 추가는 배포 운영자가 실행 이미지를 빌드해 제공한다. 실행 중 인터넷 접근과 패키지 다운로드는 허용하지 않는다. pandas나 `collect()`는 메모리에 데이터를 적재하므로 대용량에는 Polars lazy 연산을 사용한다. 모든 Python 알고리즘이 1억 행을 처리할 수 있다는 보장은 없다.

코드 실패 시 짧은 오류 내용을 표시한다. 출력은 일반 스칼라 컬럼을 가진 Parquet여야 하며 중첩 컬럼·비어 있는 결과는 등록하지 않는다. 코드와 원본 버전, 설정 해시, 실행 이미지 식별자는 생성한 데이터셋의 전처리 메타데이터로 보관한다. 코드에 자격증명을 하드코딩하지 않는다. 같은 workspace의 결과 데이터셋 접근자는 이 설정도 볼 수 있다.

## 실행 시간과 저장 공간

관리자가 활성화한 실행 이미지에서 코드를 실행합니다. 실행 제한 시간은 기본 60초이며 1~3,600초 사이에서 변경할 수 있습니다. 입력 스냅샷 준비와 결과 검증 시간은 이 제한에 포함되지 않습니다. 출력 파일 한도는 기본 1GiB입니다. 실행 시간이나 메모리·출력 한도를 넘기면 결과를 게시하지 않습니다.

운영자가 이미지를 변경할 때에는 사용자 코드에서 쓰는 라이브러리, 이미지 버전, 출력 디렉터리 권한도 함께 확인하세요. [Docker·Kubernetes 설치 및 출력 제한](preparation-runtime.ko.md)
