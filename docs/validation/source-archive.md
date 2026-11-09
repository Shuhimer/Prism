# 설치 ZIP 범위 정리 · 2026-11-09

기준 `342bd3e`의 전체 Git archive ZIP은 131,770,211 B(125.67 MiB)였습니다. 추적 파일 155.5MB 중 문서가 143.0MB였고, PNG 1,188개가 133.8MB였습니다. 의존성 폴더·가상환경·빌드 출력이 Git에 들어간 원인은 아닙니다. `.dockerignore`는 이미 문서·검증 자료를 운영 이미지에서 제외했지만 GitHub Download ZIP에 적용되지 않았습니다.

`.gitattributes`의 `export-ignore`로 테스트, 벤치마크, CI, 연구/검증 기록과 문서 캡처를 기본 제외합니다. 설치/운영/사용자 문서에서 실제로 참조하는 이미지는 파일 단위 예외로 유지합니다. 검증 문서 링크는 GitHub 주소로 바꿔 ZIP 내부의 끊어진 상대 경로를 방지했습니다. 원본 테스트와 검토 설명은 Git checkout에 보존합니다. 반복 캡처·원시 결과는 Git에서 제거하며 현재 보관 정책은 [검증 안내](README.md)를 따릅니다.

정리한 설치 ZIP은 약 **28.2 MiB**로 기존보다 약 **78% 작습니다**. 필요한 UI 안내 이미지 211개를 유지합니다. Dockerfile, 프런트엔드 잠금 파일과 전체 실행 소스, Python runtime lock, 격리 Python Dockerfile, 배포 구성, 사용자/설치 가이드의 참조 이미지가 남는 것을 실제 Git archive TAR로 검사했습니다. 문서에 없는 검증 이미지와 제외 대상 코드가 재포함되지 않는 것도 검사합니다.

재현: `python scripts/update_source_archive.py --check`, `pytest backend/tests/contracts/test_source_archive.py`, `git archive --format=zip --output=/tmp/prism-install.zip HEAD`. 새 가이드 이미지는 문서에서 참조한 뒤 명시적으로 `git add -f`하고 생성 스크립트로 보존 목록을 갱신해야 합니다. Git clone에는 제외 정책이 적용되지 않습니다.

2026-11-09 후속 정리에서는 문서용 이미지 211개를 보존하고 불필요한 캡처·결과 1,834개(약 111.3 MiB)를 현재 소스에서 제거했습니다. 사용자 가이드용 32개는 검증 폴더에서 가이드 이미지 폴더로 이동했습니다. 이는 현재 체크아웃의 정리이며 Git 과거 이력은 다시 작성하지 않습니다. 이미 ZIP에서 제외되던 파일이 대부분이므로 설치 ZIP 크기의 감소는 작습니다.

후속 정리의 계약 테스트 73개가 통과했습니다. 실제 설치 ZIP은 28.17 MiB이며 문서용 이미지 211개와 모든 참조 경로를 확인했습니다. 원시 검증 결과 파일은 ZIP과 현재 추적 파일 모두에서 제외됩니다.

분석 모델 재검토 후 추적 파일을 다시 확인했으며, 새 이미지·원시 로그·실행 결과는 커밋되지 않았습니다. 문서 이미지 211개는 모두 사용자 문서에서 참조하므로 유지합니다. `tools/`에 있던 검토 회차 집계 테스트는 `backend/tests/analytics/test_analysis_review_accounting.py`로 옮겨 모듈별 테스트에 포함하고 설치 ZIP에서 제외했습니다. 재현 가능한 검증 도구와 회귀 테스트는 기존 보관 정책에 따라 유지합니다.
