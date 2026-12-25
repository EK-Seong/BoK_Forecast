type RecordRow = Record<string, any>;

export function actualByPeriod(actuals: RecordRow[]): Map<string,number> {
  return new Map(actuals.filter(r=>Number.isFinite(r.actual_latest))
    .map(r=>[r.target_period,r.actual_latest]));
}

// The report defines the time axis. Later observations are display-only:
// they do not move the forecast boundary or enter any model estimate.
export function comparisonSeries(actuals: RecordRow[], forecasts: RecordRow[], corrections: RecordRow[],
                                 previous: Map<string,number>, method: string, years: number) {
  const realized = actualByPeriod(actuals);
  const bank = new Map(forecasts.map(f=>[f.target_period, f.bok_forecast]));
  const model = new Map(corrections.filter(c=>c.method===method)
    .map(c=>[c.target_period, c.corrected_forecast]));
  const history = [...realized.keys()].filter(p=>p<forecasts[0].target_period)
    .sort().slice(-(years ? years*2 : 1));
  return history.concat([...bank.keys()]).map(period=>({
    period,
    actual:realized.get(period) ?? null,
    bok:bank.get(period) ?? null,
    corrected:model.get(period) ?? null,
    prior:bank.has(period) ? previous.get(period) ?? null : null,
  }));
}
