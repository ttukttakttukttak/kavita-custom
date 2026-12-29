# kavita-custom

시리즈·볼륨 대표 커버와 잠긴 커버만 유지하고, **비대표 회차(챕터)별 커버 생성을 건너뛰도록** 하며, **EPUB 파일명에 권·화(`v1 c0001` 등)가 명시된 경우 메타데이터를 유지한 채 파일명의 권·화 번호로 묶도록** 패치한 Kavita `v0.9.2` 커스텀 빌드입니다.  
기존 `kavita.db`, 읽기 진행도(`AppUserProgresses`), OPDS, Mihon Kavita 확장 및 웹 UI와 그대로 호환됩니다.

## 구성 파일

- `patches/skip-chapter-covers.patch`: `Kavita.Services/MetadataService.cs` (`v0.9.2`) 패치 파일
  - 환경변수 `KAVITA_SKIP_CHAPTER_COVERS`로 동작을 제어합니다(이미지 기본값: `true`).
  - `KAVITA_SKIP_CHAPTER_COVERS=false` 또는 `0`으로 설정하면 기존 공식 동작으로 돌아갑니다.
- `patches/epub-filename-vol-chap.patch`: `Kavita.Services` (`v0.9.2`) EPUB 파일명 권·화 파싱 패치 파일
  - `Scanner/BookParser.cs`: 메타데이터 읽기가 켜져 있어도 파일명에서 권과 화가 모두 파싱되면 `Volumes`/`Chapters`(및 `ComicInfo.Volume`/`ComicInfo.Number`)만 파일명 값으로 덮어씁니다. 작가·줄거리·태그 등 나머지 OPF 메타데이터는 그대로 유지됩니다.
  - `EntityNamingService.cs`: 도서·라이트노벨 라이브러리에서 한 권에 여러 화가 묶인 경우 첫 화 제목 대신 표준 권 이름(`Volume 1` 등)으로 표시합니다.
  - `SeriesService.cs`: 도서·라이트노벨 라이브러리에서도 화 번호가 부여된 챕터가 있을 때 회차(챕터) 탭에 표시합니다.
  - 환경변수 `KAVITA_EPUB_FILENAME_VOL_CHAP`로 동작을 제어합니다(이미지 기본값: `true`).
  - `KAVITA_EPUB_FILENAME_VOL_CHAP=false` 또는 `0`으로 설정하면 기존 공식 동작으로 돌아갑니다.
- `wwwroot/custom-chapter-list.css`: 시리즈·볼륨 상세 화면의 회차(`호`/`챕터`/`스페셜`) 탭을 썸네일 카드 대신 컴팩트한 리스트 뷰로 표시하는 커스텀 CSS (`/kavita/wwwroot/index.html`에 자동 주입)
- `Dockerfile`: `Kareadita/Kavita` `v0.9.2` 소스에서 `Kavita.Services.dll`(및 `.pdb`)만 빌드해 고정 digest 공식 이미지(`jvmilazz0/kavita@sha256:699638256eaf484bb634deb9a68dbf93b9aeb77562bfe2f90c9b57dbdfff2571`)에 덮어씌우고, `custom-chapter-list.css`를 주입하는 멀티스테이지 빌드 파일
- `cleanup_chapter_covers.py`: Python 3 표준 라이브러리만으로 작성된 기존 회차 커버 정리 스크립트 (기본값 dry-run, `--execute` 지정 시 실제 적용)
- `docker-compose.yml`: `ghcr.io/ttukttakttukttak/kavita-custom:latest` 실행을 위한 Compose 설정 예시
- `.github/workflows/docker-publish.yml`: `linux/amd64`, `linux/arm64` 멀티아키텍처 이미지를 GHCR(`ghcr.io`)에 자동 빌드·배포하는 GitHub Actions 워크플로

## 빌드 및 실행

### 방법 1: GHCR 이미지로 바로 실행

`docker-compose.yml`의 `volumes`, `ports`, `TZ` 등을 환경에 맞게 수정한 뒤 실행합니다.

```sh
docker compose up -d
```

### 방법 2: 로컬에서 직접 빌드 후 실행

```sh
docker build -t ghcr.io/ttukttakttukttak/kavita-custom:latest .
docker compose up -d
```

또는 `docker-compose.yml`에서 `# build: .` 주석을 해제한 뒤 `docker compose up -d --build`로 실행할 수 있습니다.

### GHCR 자동 빌드 (GitHub Actions)

`main`/`master` 브랜치 또는 `v*` 태그(예: `v0.9.2`)가 push되거나 수동 실행(`workflow_dispatch`)되면 `.github/workflows/docker-publish.yml`이 `linux/amd64`, `linux/arm64` 이미지를 빌드해 `ghcr.io/ttukttakttukttak/kavita-custom`에 자동으로 게시합니다. PR에서는 푸시 없이 빌드 검증만 수행합니다.

- 기본 브랜치 push 시: `:main`(또는 `:master`), `:latest`, `:sha-<short>`
- `v*` 태그 push 시 (예: `v0.9.2`): `:0.9.2`, `:0.9`, `:sha-<short>` (기본 브랜치와 함께 push된 경우 `:latest` 포함)

```sh
docker pull ghcr.io/ttukttakttukttak/kavita-custom:latest
```

### 환경변수

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `KAVITA_SKIP_CHAPTER_COVERS` | `true` | `false` 또는 `0`으로 설정하면 비대표 회차 커버 생성을 건너뛰는 패치를 비활성화합니다. |
| `KAVITA_EPUB_FILENAME_VOL_CHAP` | `true` | `false` 또는 `0`으로 설정하면 EPUB 파일명 권·화 파싱 패치를 비활성화합니다. |

## 기존 회차 커버 정리 (`cleanup_chapter_covers.py`)

이미 생성된 비대표 회차 커버 DB 참조와 디스크 이미지 파일을 정리하려면 제공된 스크립트를 사용할 수 있습니다.

> **주의**: `--execute`를 실행하기 전에 **반드시 Kavita 컨테이너를 중지하고 `kavita.db`와 `covers/` 디렉터리를 백업**하세요.

1. **Dry-run (미리보기, 실제 변경 없음)**

```sh
python3 cleanup_chapter_covers.py --db ./config/kavita.db --covers-dir ./config/covers
```

2. **실제 적용**

```sh
python3 cleanup_chapter_covers.py --db ./config/kavita.db --covers-dir ./config/covers --execute
```

### 보존 대상 및 주요 옵션

- **보존 대상**: 시리즈·볼륨 대표 커버, `CoverImageLocked = 1`인 잠긴 회차 커버, `ImageFile.Kind != 0` 항목, 그리고 `Series`·`Volume`·`Chapter`·`AppUserProgresses` 데이터.
- **주요 옵션**:
  - `--db-only`: 디스크 파일은 삭제하지 않고 SQLite DB 참조만 정리합니다.
  - `--no-vacuum`: 정리 후 `VACUUM` 단계를 건너뜁니다.
  - `--allow-wal`: 비어 있지 않은 `-wal` 파일이 존재해도 실행을 허용합니다(기본값은 중지 후 경고).

## 롤백 방법

1. **이미지 교체 없이 기존 동작만 임시 복구**  
   컨테이너 환경변수에 `KAVITA_SKIP_CHAPTER_COVERS=false` 또는 `KAVITA_EPUB_FILENAME_VOL_CHAP=false`를 설정하고 재기동합니다.

2. **공식 이미지로 완전 롤백**  
   `docker-compose.yml`에서 `image:`를 `jvmilazz0/kavita:0.9.2`(또는 `jvmilazz0/kavita:latest`)로 되돌린 뒤 다시 실행합니다.

   ```sh
   docker compose up -d
   ```

## 참고 사항

- 현재 패치와 `Dockerfile` 베이스 이미지 digest는 Kavita **`v0.9.2`** 기준으로 고정되어 있습니다.
- 상위 버전으로 업데이트할 때는 `patches/skip-chapter-covers.patch`와 `patches/epub-filename-vol-chap.patch`의 적용 가능 여부를 확인하고, `Dockerfile`의 `KAVITA_TAG`와 베이스 이미지 digest를 함께 갱신해야 합니다.

## 라이선스

이 저장소와 빌드되는 Docker 이미지는 업스트림 [Kareadita/Kavita](https://github.com/Kareadita/Kavita)와 동일하게 **GNU General Public License v3.0**(GPL-3.0)을 따릅니다. 자세한 내용은 [LICENSE](./LICENSE)를 참고하세요.
