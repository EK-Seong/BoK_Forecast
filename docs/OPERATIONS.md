# 운영 절차

## 최초 설정

1. `EK-Seong/BoK_Forecast`의 `main`을 보호하고 PR 승인 1명을 요구합니다.
2. 공동저자에게 GitHub 관리자와 Cloudflare 관리자 권한을 부여하고 2FA·복구키를 확인합니다.
3. Repository secret `KOSIS_API_KEY`를 등록합니다. 키는 코드, 로그, Cloudflare 환경변수에 넣지 않습니다.
4. GitHub Pages를 Actions source로 켜고 Cloudflare Pages Git 연동을 설정합니다.
5. Zenodo에서 GitHub 저장소 연동을 켭니다.

## 한국은행 전망 PR 검토

`monitor-bok.yml`은 평시 매일 09:10 KST, 2·5·8·11월 19일~월말(UTC)에는 매시 17분·47분에 RSS 확인을 예약합니다. GitHub Actions 사정에 따라 실행이 지연될 수 있습니다. 같은 발표의 전문과 요약 중 B0000502 요약만 추출하며, 검토 PR이 열려 있으면 추가 생성을 보류합니다. 누락된 과거 발표가 RSS에서 빠진 경우에는 수동 수집이 필요합니다.

1. PR 본문의 workflow 링크에서 `bok-review-evidence` artifact를 받아 PNG를 공식 PDF 페이지와 대조합니다. 검토 이미지는 공개 사이트·Git 이력에 넣지 않습니다.
2. artifact JSON의 대상 반기, 수치, 페이지, PDF URL과 SHA-256을 확인합니다.
3. 연간값과 반기 평균의 대략적 일치, 전회 대비 변화, 숫자 범위를 확인합니다.
4. CI의 parser, MATLAB parity, no-future-leakage, 정적 빌드 테스트가 모두 통과했는지 봅니다.
5. 이상이 없으면 병합합니다. PDF 구조 변경·상충값이면 병합하지 말고 Issue에서 파서를 수정합니다.

병합 뒤 Cloudflare와 GitHub Pages의 `/data/site.json` `build_hash`가 10분 안에 같은지 확인합니다.

## CPI PR 검토

KOSIS 작업은 매일 09:20 KST에 예약됩니다. `data/cpi_vintages.csv`를 변경하는 검토 PR이 열려 있으면 중복 수집을 보류합니다. 새 월이나 개정이 없으면 파일을 변경하지 않습니다. PR에서 최초 수집값과 출처가 유지되고 최신값과 해당 기준년만 개정됐는지 확인합니다. 6월·12월 자료가 새로 들어와 반기가 완성되면 성과표까지 원문과 검토한 뒤 병합합니다.

2025=100 기준 개편으로 전국 총지수는 `DT_1M25003`, 항목 `T`, 지역 `T10`을 사용합니다. 2026년 11월까지의 전망은 구기준 실적으로 추정하며, 개편된 수치는 최신 성과 평가와 개편 이후 새 전망에 사용합니다. 과거 자료를 보완한 값은 최초 공표치로 간주하지 않습니다. 공식 최초 공표를 확인한 월만 `is_official_first_release`를 설정하세요.

## 버전과 DOI

- 전망: `git tag outlook-202605 && git push origin outlook-202605`
- 실적: `git tag actual-2025H2 && git push origin actual-2025H2`

태그 작업이 GitHub Release 자산을 만들면 Zenodo draft의 제목, 저자, 설명, 라이선스를 확인한 후 발행합니다. DOI를 README와 사이트 데이터 페이지에 추가하는 변경은 별도 PR로 남깁니다.

## 장애 대응

- PDF 추출 실패: 공개 CSV를 수정하지 않습니다. 자동 Issue의 원문과 로그를 보며 새 레이아웃 fixture를 추가합니다.
- KOSIS 응답 구조 변경: 빈 결과를 성공으로 처리하지 않습니다. 키 만료, 표 코드, 항목 코드를 확인합니다.
- 한 호스트 실패: 정상 호스트 주소를 공지하고 실패 호스트만 직전 성공 배포로 롤백합니다.
- 두 호스트 실패: 최신 GitHub Release의 사이트 ZIP을 새 Pages 프로젝트 또는 Nginx 정적 루트에 배포합니다.
- 계정 인수인계: 새 담당자가 실제로 수동 workflow와 Release 복구 배포를 수행한 뒤 기존 담당자 권한을 제거합니다.

매월 Actions 실패 이력을 확인하고, 분기마다 복구 훈련, 매년 서울대 도메인·호스팅·예산·관리자 승계를 점검합니다.
