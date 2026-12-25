# 이중 호스팅과 장기 보존

## 1. Cloudflare Pages — 주 호스트

GitHub 저장소를 Pages 프로젝트에 연결하고 다음 값을 설정합니다.

| 설정 | 값 |
|---|---|
| Production branch | `main` |
| Framework preset | Astro |
| Build command | `pip install . && python -m bok_forecast build --root . && npm ci && npm run build` |
| Build output | `dist` |
| Root directory | `/` |
| 환경변수 | `PYTHON_VERSION=3.12`, `NODE_VERSION=24`, `ASTRO_TELEMETRY_DISABLED=1` |

Cloudflare의 Git 연동이 `main` 병합을 감지해 배포합니다. 실패하면 직전 성공 배포가 계속 서비스됩니다. 사용자 도메인은 Pages의 Custom domains에서 추가하고 서울대 DNS에 안내된 CNAME을 신청합니다.

## 2. GitHub Pages — 독립 미러

Repository Settings → Pages → Source를 **GitHub Actions**로 지정합니다. `.github/workflows/deploy-pages.yml`이 최신 main에서 Python 산출물과 Astro 사이트를 다시 만든 뒤 배포합니다. 외부 미러가 있다면 `/data/site.json`의 `build_hash`가 같은지 자동 갱신 후 10분 이내 확인합니다.

## 3. 서울대 도메인

희망 구조는 `연구사이트.snu.ac.kr CNAME <project>.pages.dev`입니다. 실제 허용 여부, 신청자 자격, SSL 검증 레코드와 담당자 승계는 정보화본부에 사전 확인해야 합니다. [서울대 서버호스팅](https://ist.snu.ac.kr/%EC%84%9C%EB%B2%84%ED%98%B8%EC%8A%A4%ED%8C%85/)과 [웹취약점 점검](https://ist.snu.ac.kr/%EC%9B%B9%EC%B7%A8%EC%95%BD%EC%A0%90-%EC%A0%90%EA%B2%80/) 절차를 따릅니다.

외부 CNAME이 불허될 때만 서울대 VM에 `dist/`를 복사한 Nginx 정적 미러를 둡니다. 애플리케이션 서버·DB·KOSIS 키는 VM에 두지 않습니다.

## 4. 반영구 보존

- 전망 발표 또는 반기 실적 확정마다 `outlook-YYYYMM` 또는 `actual-YYYYHn` 태그를 만듭니다.
- 태그는 GitHub Release에 정적 사이트 ZIP, 정규화 데이터 ZIP, Excel을 자동 첨부합니다.
- 저장소를 Zenodo와 연결하고 새 GitHub Release를 보존해 DOI를 발급합니다. [Zenodo GitHub 연동](https://help.zenodo.org/docs/github/)
- GitHub 조직/저장소와 Cloudflare 계정에 최소 두 명의 관리자를 두고 각자 2FA와 별도 보관 복구키를 사용합니다.
- 분기마다 새 빈 디렉터리에 Release ZIP과 태그로 복구 배포하고, 매년 도메인·예산·후임 담당자를 확인합니다.
