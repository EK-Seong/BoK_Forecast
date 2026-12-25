export const sections = ["home", "forecasts", "performance", "method", "data"] as const;
export type Language = "ko" | "en";
export type Section = (typeof sections)[number];

export const copy = {
  ko: {
    siteName: "한국은행 물가전망 보정",
    shortName: "BOK Forecast Lab",
    description: "한국은행 소비자물가 전망을 발표 당시 정보만으로 보정하고, 같은 표본에서 성과를 추적합니다.",
    nav: { home: "최신 전망", forecasts: "전망 탐색", performance: "성과 비교", method: "방법론", data: "데이터·상태" },
    badge: "독립 연구 프로젝트",
    notice: "본 결과는 한국은행의 공식 전망이 아닙니다.",
    language: "EN",
    skip: "본문으로 건너뛰기",
    footer: "Seong–Lee (2025)의 재귀적 실시간 보정 방법을 구현합니다.",
  },
  en: {
    siteName: "BOK Inflation Forecast Corrections",
    shortName: "BOK Forecast Lab",
    description: "Real-time corrections of Bank of Korea CPI forecasts using only information available at each release, with like-for-like performance tracking.",
    nav: { home: "Latest", forecasts: "Explorer", performance: "Performance", method: "Method", data: "Data & status" },
    badge: "Independent research project",
    notice: "These are not official forecasts of the Bank of Korea.",
    language: "한국어",
    skip: "Skip to content",
    footer: "Implements the recursive real-time corrections in Seong–Lee (2025).",
  },
} satisfies Record<Language, Record<string, unknown>>;

export const pageCopy = {
  ko: {
    home: ["새 전망이 나올 때마다, 같은 정보로 다시 묻습니다", "한국은행 전망의 체계적 오차를 AR(1), ME, 상태의존 보정으로 조정합니다. h=0–3만 공식 보정 범위이며 이후 시계는 원 전망만 표시합니다."],
    forecasts: ["전망의 모든 빈티지를 한 화면에서", "발표일, 대상 반기, 시계와 방법을 골라 원 전망과 실시간 보정치를 비교하세요."],
    performance: ["공통 표본에서 확인하는 예측 성과", "RMSE, MAE, 평균오차와 BOK 대비 RRMSFE를 시계별·기간별로 비교합니다."],
    method: ["미래를 보지 않는 재귀적 보정", "모든 계수와 창 길이는 각 전망 발표 당시 이용 가능했던 실적만으로 추정합니다."],
    data: ["출처부터 배포 해시까지 공개", "정규화 CSV가 단일 원본이며 JSON, Excel과 이 화면은 자동으로 재생성됩니다."],
  },
  en: {
    home: ["Every new outlook, corrected with the same information set", "We adjust systematic errors in BOK forecasts using AR(1), ME and state-dependent methods. Official corrections cover h=0–3; longer horizons show BOK values only."],
    forecasts: ["Every forecast vintage in one explorer", "Filter by release, target half, horizon and method to compare the original and real-time-corrected forecasts."],
    performance: ["Forecast performance on a common sample", "Compare RMSE, MAE, mean error and RRMSFE against the BOK by horizon and evaluation period."],
    method: ["Recursive corrections without looking ahead", "Every coefficient and window choice uses only outcomes available when the forecast was published."],
    data: ["Sources, status and build provenance", "Normalized CSV is the single source of truth; JSON, Excel and this site are regenerated automatically."],
  },
} satisfies Record<Language, Record<Section, [string, string]>>;
