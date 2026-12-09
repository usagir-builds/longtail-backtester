// Recompute a comparison from the completed candles embedded in the report.
function compareCandles(candles, fast, slow, fee, slippage, capital) {
    if (!candles.slice(slow).some(candle => candle.volume > 0)) return null;

    const costMultiplier = 1 - (fee + slippage) / 10000;
    const closes = candles.map(candle => candle.close);
    const average = (end, window) =>
        closes.slice(end - window, end).reduce((sum, close) => sum + close, 0) / window;
    let equity = capital, benchmark = capital;
    let peak = capital, holdPeak = capital;
    let drawdown = 0, holdDrawdown = 0;
    let long = false, holding = false, fills = 0;

    for (let day = slow; day < candles.length; day++) {
        const {open, close, volume} = candles[day];
        const overnight = open / closes[day - 1];
        if (long) equity *= overnight;
        if (holding) benchmark *= overnight;
        if (volume > 0) {
            if (!holding) {
                benchmark *= costMultiplier;
                holding = true;
            }
            const desired = average(day, fast) > average(day, slow);
            if (desired !== long) {
                equity *= costMultiplier;
                long = desired;
                fills++;
            }
        }
        if (long) equity *= close / open;
        if (holding) benchmark *= close / open;
        peak = Math.max(peak, equity);
        holdPeak = Math.max(holdPeak, benchmark);
        drawdown = Math.min(drawdown, equity / peak - 1);
        holdDrawdown = Math.min(holdDrawdown, benchmark / holdPeak - 1);
    }
    return {equity, benchmark, drawdown, holdDrawdown, fills, days: candles.length - slow};
}

if (typeof document !== 'undefined') {
    const form = document.querySelector('#scenario-form');
    const pools = JSON.parse(document.querySelector('#scenario-data').textContent);
    const status = document.querySelector('#scenario-status');
    const table = document.querySelector('#scenario-results');
    const percent = (value, signed = false) => {
        const rounded = (value * 100).toFixed(1);
        const prefix = signed && Number(rounded) > 0 ? '+' : '';
        return prefix + (rounded === '-0.0' ? '0.0' : rounded) + '%';
    };
    const usd = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});
    form.closest('details').hidden = false;
    form.addEventListener('submit', event => {
        event.preventDefault();
        const {fast, slow, fee, slippage, capital} = Object.fromEntries(
            [...new FormData(form)].map(([name, value]) => [name, Number(value)])
        );
        table.hidden = true;
        if (![fast, slow, fee, slippage, capital].every(Number.isFinite) ||
            !Number.isInteger(fast) || !Number.isInteger(slow) || fast < 1 || fast >= slow ||
            fee < 0 || slippage < 0 || fee + slippage >= 10000 || capital <= 0) {
            status.textContent = 'Use whole windows with 1 ≤ fast < slow, positive capital, and costs below 10,000 bps.';
            return;
        }
        const rows = [];
        const omitted = [];
        for (const pool of pools) {
            const result = compareCandles(pool.candles, fast, slow, fee, slippage, capital);
            if (!result) {
                omitted.push(pool.label);
                continue;
            }
            const row = document.createElement('tr');
            const values = [pool.label, result.days, percent(result.equity / capital - 1, true),
                percent(result.benchmark / capital - 1, true), percent(result.drawdown),
                percent(result.holdDrawdown), usd.format(result.equity), result.fills];
            values.forEach((value, index) => {
                const cell = document.createElement(index === 0 ? 'th' : 'td');
                if (index === 0) cell.scope = 'row';
                cell.textContent = value;
                row.append(cell);
            });
            rows.push(row);
        }
        table.tBodies[0].replaceChildren(...rows);
        table.hidden = rows.length === 0;
        status.textContent = omitted.length
            ? 'Insufficient candles or trading volume after warm-up for ' + omitted.join(', ') + '.'
            : `Scenario updated for ${rows.length} ${rows.length === 1 ? "pool" : "pools"}.`;
    });
}
