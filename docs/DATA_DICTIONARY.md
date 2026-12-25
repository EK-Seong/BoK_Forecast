# 데이터 사전

CSV가 단일 원본입니다. Excel·JSON·사이트 표를 직접 수정하지 않습니다.

## `data/releases.csv`

| 열 | 설명 |
|---|---|
| `release_id` | 발표 빈티지 `YYYYMM` |
| `release_date` | 발표 기준일. 과거 워크북은 월 1일로 정규화 |
| `page_url`, `pdf_url` | 한국은행 공식 게시물·첨부 URL |
| `pdf_sha256` | 다운로드한 PDF의 SHA-256 |
| `extraction_status` | `migrated`, `pdf_checked` (PDF 대조), `manual_verified`, `auto_validated` (자동 검증), `needs_review` (수동 추출·미검증) |
| `reviewed_by`, `reviewed_at` | 검토 책임과 시각 |

## `data/forecasts.csv`

`release_id`, `release_date`, `target_period(YYYYH1/H2)`, `period_order`, `issue_order`, `horizon_quarters`, `bok_forecast`, `source_page_url`, `source_pdf_url`, `source_pdf_page`, `source_table`, `review_status`를 가집니다. `horizon_quarters`는 논문의 시계이며 현재 2·8월 발표는 `h=1,3,5`, 5·11월은 `h=0,2,4,6`입니다.

`data/actuals.csv`는 기존 워크북에서 이관한 논문 비교용 최신 실적의 정식 입력입니다. `data/cpi_vintages.csv`에서 완성된 반기 값이 있으면 같은 `target_period`의 최신/최초 빈티지 열을 빌드 시 결합합니다. `data/processed/*`, `public/data/*`, Excel은 모두 생성 산출물입니다.

## `data/cpi_vintages.csv`

| 열 | 설명 |
|---|---|
| `observation_month` | 관측월 `YYYYMM` |
| `cpi_index` | 현재 수집값(호환 열) |
| `base_year` | KOSIS 응답의 기준년 |
| `collected_at` | 마지막 수집 UTC 시각 |
| `first_value` | 최초 보관한 지수 스냅샷. 과거 백필은 공식 최초 공표치가 아님 |
| `first_base_year`, `first_source_url`, `first_collected_at` | 최초 보관 기준년, 출처, 수집시점. 개편 후에도 유지 |
| `latest_value` | 최신 공식 값 |
| `is_official_first_release` | 최초 공표 때 수집했는지 여부 |
| `source_url` | KOSIS 공식 표 URL |

반기 실적은 `100 × (해당 반기 6개월 CPI 합 / 전년 같은 반기 합 − 1)`입니다. 양쪽 반기의 12개월이 모두 있고 기준년이 일치할 때만 계산합니다. 2026년 11월까지 발표된 보정치에는 기존 실적과 2020년 기준 월별 자료를 사용하고, 최신 성과에는 개편된 실적을 사용합니다.

## `corrections.csv`

한국은행 값과 `corrected_forecast`, `adjustment`, 추정 표본 수, ME 선택 창, `model_version`을 방법별로 저장합니다. 예측오차 정의는 `actual − BOK`이며 화면 값은 소수점 첫째 자리입니다. `h≥4` 행은 생성하지 않습니다.

## `performance.csv`

`evaluation_end`, 시계, 방법, 공통 표본 수 `n`, `rmse`, `mae`, `mean_error`, `bok_rmse`, `rrmsfe`, 실적 빈티지를 저장합니다. `rrmsfe < 1`이면 같은 관측치에서 보정 전망의 RMSE가 더 작습니다.

`public/data/site.json`의 `build_hash`는 생성시각을 제외한 모든 데이터 레코드의 안정적 SHA-256 앞 12자리입니다. 두 호스트가 같은 값을 보이면 같은 데이터 빌드입니다.
