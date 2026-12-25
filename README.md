# Are the Bank of Korea's Inflation Forecasts Biased toward the Target?
Seong and Lee (2025) - "Are the Bank of Korea's Inflation Forecasts Biased toward the Target?"

#### How to access to the replication code and data?
You can either download [SeongLee2025_replication.zip](SeongLee2025_replication.zip) or clone this repo to your local environment.

#### Real-time Forecasts and Bias Corrections
[한국어 대시보드](https://ek-seong.github.io/BoK_Forecast/ko/) · [English dashboard](https://ek-seong.github.io/BoK_Forecast/en/) · [Excel](https://ek-seong.github.io/BoK_Forecast/downloads/bokForecast.xlsx)

[Streamlit prototype](https://bok-inflation-forecast.streamlit.app/)

## Summary

The Bank of Korea (BoK) regularly publishes the <i>Economic Outlook </i>, offering forecasts for key macroeconomic variables such as GDP growth, inflation, and unemployment rates.

This study examines whether the BoK’s inflation forecasts exhibit bias, specifically a tendency to align with its inflation target.

![figure_3](/figures/figure_3.png)

Figure above illustrates the forecast and realized values of the CPI inflation rate in Korea since 2012.

The shaded area represents the range of the Bank of Korea’s inflation target; the dotted line represents the point target.

The dashed lines depict the projection paths from the respective issues.

When actual inflation is below the target, the inflation forecast tends to be overestimated, and vice versa.

![figure_6](/figures/figure_6.png)

We display the ordered pairs $(y_{h,t}, y_t)$ in Figure above, with the realization on the y-axis and the forecast on the x-axis. Each panel corresponds to a different forecast horizon.

The black circles represent the paired realization and forecast observations.

The red line is the $45^\circ$ line passing through the origin, referred to by Mincer and Zarnowitz (1969) as the Line of Perfect Forecast (LPF).

The blue dashed line indicates the estimated regression line (RL) of the equation $y_t = \alpha + \beta y_{h,t} + v_{h,t}$.

If the regression line lies exactly on the line of perfect forecast, the forecast is unbiased.

We extend the Mincer and Zarnowitz (1969) test to incorporate state-dependency, defining the state of the economy based on whether realized inflation falls below the target at the time of the forecast.

Our analysis reveals that the BoK’s inflation forecasts are biased under this state-dependent framework.

![figure_8](/figures/figure_8.png)

Furthermore, we show that applying an AR(1) bias correction strategy enhances forecast accuracy, as demonstrated by a reduction in root mean square error.

The results are illustrated in Figure above.

The x-axis represents the window size; the y-axis shows the ratio of RMSEs (RRMSE) between the BoK’s forecasts and each bias-correction strategy.

An RRMSE below 1 indicates that the corresponding strategy outperforms the BoK’s forecast.

The black line with circles represents the RRMSEs for the AR(1) bias-correction strategy.

The results show that the AR(1) strategy improves forecasts across all horizons except for the longest one, $h=3$.

---

# BOK Forecast Lab

한국은행 반기 소비자물가 전망을 발표 당시 정보만으로 보정하고, 실적 확정 뒤 같은 표본에서 성과를 비교하는 재현 가능한 연구 사이트입니다. 정적 Astro/Plotly 사이트이므로 운영 서버나 데이터베이스가 필요하지 않습니다.

> 독립 연구 결과이며 한국은행의 공식 전망이 아닙니다.

## 구현 범위

- 기존 `bokForecast.xlsx`의 `cpi` 시트를 정규화하고 2024년 8월–2026년 5월 전망을 공식 PDF로 백필했습니다.
- AR(1), ME, SD-AR(1), SD-ME를 `h=0,1,2,3`에만 계산합니다. AR(1)이 화면 기본값입니다.
- 저장된 MATLAB 복제 결과와 네 방법의 공통 셀을 소수점 첫째 자리까지 일치시키는 테스트를 포함합니다.
- KOSIS [전국 소비자물가지수](https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1M25003) (2025=100, `DT_1M25003`, 항목 `T`, 전국 `T10`)를 수집해 같은 기준년의 6개월 합계 전년동기비를 계산합니다. 2026년 12월 개편 전 전망은 이전 정보집합으로 보존합니다.
- `/ko`와 `/en`에서 같은 JSON을 읽으며 Plotly hover, zoom, 범례 토글과 CSV/Excel 다운로드를 제공합니다.
- 한국은행 PDF 감시, KOSIS 갱신, 검토 PR, GitHub Pages 미러, 태그별 Release 아카이브가 GitHub Actions에 정의돼 있습니다.

## GitHub Pages

`main`의 변경 사항을 테스트한 뒤 배포합니다. Pages 설정에서 GitHub Actions를 선택하세요. 사이트 빌드에는 API 키가 필요 없습니다. 월별 CPI 수집을 시작하려면 저장소의 Actions secrets에 `KOSIS_API_KEY`를 추가하세요. 자동 PR 생성은 Settings → Actions → General에서 허용해야 합니다. 키를 저장소에 커밋하지 마세요.

## 로컬 실행

```bash
python -m venv .venv
source .venv/bin/activate  # PowerShell: .venv\\Scripts\\Activate.ps1
python -m pip install -e ".[dev]"
python -m bok_forecast build --root .
pytest -q
npm ci
npm run dev
```

정적 빌드는 `npm run build`, 결과는 `dist/`입니다. Python 빌드는 다음 공개 인터페이스를 항상 재생성합니다.

- `/data/latest.json`
- `/data/forecasts.csv`
- `/data/performance.csv`
- `/downloads/bokForecast.xlsx`

## 저장소 구조

```text
data/                 정식 입력 CSV, 수기 검증 백필, CPI 빈티지, 생성 CSV
pipeline/bok_forecast PDF·KOSIS·모형·성과·내보내기 코드
public/data           사이트가 읽는 고정 데이터 인터페이스
src/                  Astro 한·영 사이트와 Plotly 화면
tests/                파서·빈티지·누출·MATLAB 재현 테스트
.github/workflows     감시, 검토 PR, 배포, 아카이브
docs/                 데이터 사전과 운영·호스팅 절차
```

운영 시작 전 [운영 절차](docs/OPERATIONS.md), [호스팅](docs/HOSTING.md), [서울대 문의 체크리스트](docs/SNU_HOSTING_CHECKLIST.md)를 확인하세요.

## 연구 인용

Eunkyu Seong and Seojeong Lee (2025), “Are the Bank of Korea’s Inflation Forecasts Biased Toward the Target?”, *Journal of Forecasting*. 사이트·코드 인용 정보는 `CITATION.cff`에 있습니다.

코드는 MIT License입니다. 파생 데이터의 출처·이용조건은 [DATA_LICENSE.md](DATA_LICENSE.md)를 따릅니다.
