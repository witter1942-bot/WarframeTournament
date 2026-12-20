# Warframe Tournament (초기 프로토타입)

## Python 설치 없이 실행할 Windows용 EXE 받기

이 프로젝트에는 Windows용 EXE를 클라우드 Windows 빌더에서 생성하는 GitHub Actions 설정이 포함되어 있습니다.

1. 이 프로젝트 ZIP을 압축 해제합니다.
2. GitHub에서 새 저장소(repository)를 만듭니다.
3. 압축 해제한 폴더의 파일 전체를 저장소에 업로드합니다. `.github/workflows/build-windows.yml`도 포함해야 합니다.
4. 저장소의 **Actions** 탭에서 **Build Windows EXE**를 선택합니다.
5. **Run workflow**를 누릅니다. (저장소에 파일을 업로드해 push하면 자동 실행될 수도 있습니다.)
6. 작업이 초록색 완료 표시로 끝나면 해당 실행 항목을 열고 **Artifacts**에서 `WarframeTournament-Windows`를 다운로드합니다.
7. ZIP을 압축 해제하고 `WarframeTournament` 폴더 안의 `WarframeTournament.exe`를 실행합니다.

빌드 과정에서만 GitHub의 Windows 서버에 Python이 설치됩니다. EXE를 실행하는 Windows 11 PC에는 Python 설치가 필요하지 않습니다. 배포할 때는 EXE 하나만 분리하지 말고 폴더 전체를 유지하세요.

## 로컬 Windows 빌드 (선택 사항)

Windows 빌드 PC에 Python이 설치되어 있다면 `build_windows.bat`을 실행해도 됩니다.

## 현재 상태

이 프로젝트는 기능 구현을 시작한 초기 프로토타입입니다. 워프레임 전체 장비 데이터 및 이미지 수집, 세부 토너먼트 진행 로직, 특수 슬롯 규칙, 티어표 기능 검증 등은 추가 개발과 테스트가 필요합니다. 완성된 최종 프로그램으로 간주하지 마세요.
