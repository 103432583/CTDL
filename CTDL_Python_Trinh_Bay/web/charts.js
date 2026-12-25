const palette = ['#087f78', '#597bb5', '#b46525', '#9a4d9c'];
const labels = {prim_binomial:'Prim / Binomial',prim_binomial_cached:'Prim / Min-Cached',prim_binary:'Prim / Binary',prim_fibonacci:'Prim / Fibonacci',mst_mergeable_binomial:'MST / Binomial',mst_mergeable_binary:'MST / Binary',binomial:'Binomial',binary:'Binary',euclidean:'Euclid',rf_pathloss:'RF',energy_battery:'Năng lượng + pin'};

const series = (rows, x, y, group = null, title = y) => {
  const map = new Map();
  for (const row of rows) {
    const key = group ? row[group] : title;
    if (!map.has(key)) map.set(key, []);
    map.get(key).push([Number(row[x]), Number(row[y])]);
  }
  return [...map].map(([label, points]) => ({label: labels[label] ?? label, points: points.sort((a, b) => a[0] - b[0])}));
};

function plot(host, title, traces, xLabel, yLabel) {
  const box = document.createElement('div'); box.className = 'subplot';
  const heading = document.createElement('h3'); heading.textContent = title;
  const canvas = document.createElement('canvas'); canvas.setAttribute('aria-label', title);
  const legend = document.createElement('div'); legend.className = 'chart-legend';
  traces.forEach(({label}, i) => {
    const item = document.createElement('span');
    item.style.setProperty('--series', palette[i % palette.length]); item.textContent = label;
    legend.append(item);
  });
  box.append(heading, canvas, legend); host.append(box);
  const points = traces.flatMap(item => item.points);
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const y0 = Math.min(0, ...ys), y1 = Math.max(1e-8, ...ys) * 1.08;
  const fmt = new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 2});
  const observer = new ResizeObserver(() => {
    if (!canvas.isConnected) { observer.disconnect(); return; }
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h || !points.length) return;
    const dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = w * dpr; canvas.height = h * dpr;
    const ctx = canvas.getContext('2d'); ctx.scale(dpr, dpr);
    const l = 54, r = w - 20, t = 17, b = h - 37;
    const xp = x => x1 === x0 ? (l + r) / 2 : l + (x - x0) / (x1 - x0) * (r - l);
    const yp = y => b - (y - y0) / (y1 - y0) * (b - t);
    ctx.font = '11px system-ui'; ctx.fillStyle = '#496579'; ctx.strokeStyle = '#dce6ed';
    ctx.textAlign = 'right';
    for (let i = 0; i <= 4; i++) {
      const y = y0 + (y1 - y0) * i / 4, py = yp(y);
      ctx.beginPath(); ctx.moveTo(l, py); ctx.lineTo(r, py); ctx.stroke();
      ctx.fillText(fmt.format(y), l - 6, py + 4);
    }
    const ticks = [...new Set(xs)].sort((a, b) => a - b);
    const period = Math.max(1, Math.ceil(ticks.length / Math.max(2, Math.floor((r - l) / 64))));
    ctx.textAlign = 'center';
    ticks.forEach((x, i) => {
      if (i % period === 0) ctx.fillText(fmt.format(x), xp(x), b + 15);
    });
    ctx.fillText(xLabel, (l + r) / 2, h - 3);
    ctx.textAlign = 'left'; ctx.fillText(yLabel, l, 11);
    traces.forEach(({points: line}, i) => {
      ctx.strokeStyle = ctx.fillStyle = palette[i % palette.length]; ctx.lineWidth = 2;
      ctx.beginPath();
      line.forEach(([x, y], j) => j === 0 ? ctx.moveTo(xp(x), yp(y)) : ctx.lineTo(xp(x), yp(y)));
      ctx.stroke();
      for (const [x, y] of line) { ctx.beginPath(); ctx.arc(xp(x), yp(y), 3, 0, Math.PI * 2); ctx.fill(); }
    });
  });
  observer.observe(canvas);
}

export const chartTitles = ['Khả năng mở rộng trên đồ thị thưa','Đối chiếu thời gian với độ phức tạp','Ảnh hưởng mật độ cạnh','Hợp nhất heap và MST đa cụm','Đặc tính Binomial Heap','Mức pin và khôi phục sự cố'];

export function renderCharts(host, bundle) {
  host.replaceChildren();
  const cards = chartTitles.map((title, i) => {
    const card = document.createElement('article'); card.className = 'chart-tile';
    const heading = document.createElement('h2'); heading.textContent = title; card.append(heading);
    if (bundle.charts.length) {
      const img = document.createElement('img'); img.src = `/charts/${bundle.charts[i]}`;
      img.alt = title; img.loading = 'lazy'; card.append(img);
    }
    host.append(card);
    return card;
  });
  if (bundle.charts.length) return;
  const d = bundle.datasets;
  plot(cards[0], 'Thời gian giữa các thuật toán', series(d.exp1_sparse_scaling, 'N', 'mean_ms', 'algorithm'), 'Số drone', 'ms');
  const fit = d.exp1_sparse_scaling.filter(row => row.algorithm === 'prim_binomial').map(row => {
    const work = (Number(row.N) + Number(row.E)) * Math.log2(Number(row.N));
    return {...row, work: work / 1e6, fitted: bundle.summary.exp1_slope_ns_per_unit * work / 1e6 + bundle.summary.exp1_intercept_ms, ratio: row.mean_ms * 1e6 / work};
  });
  plot(cards[1], 'Hồi quy tuyến tính', [...series(fit,'work','mean_ms',null,'Thực nghiệm'), ...series(fit,'work','fitted',null,'Đường khớp')], '(V + E) log₂ V / 1 triệu', 'ms');
  plot(cards[1], 'Tỉ số chuẩn hóa', series(fit,'N','ratio',null,'Tỉ số'), 'Số drone', 'ns / đơn vị');
  plot(cards[2], 'Thời gian theo mật độ', series(d.exp2_density_impact,'density','mean_ms','algorithm'), 'Mật độ', 'ms');
  plot(cards[3], 'Chỉ đo UNION', series(d.exp3a_union_micro,'total_elements','mean_ms','heap_type'), 'Số phần tử', 'ms');
  plot(cards[3], 'Toàn bộ MST hợp nhất', series(d.exp3b_mst_mergeable,'N','mean_ms','algorithm'), 'Số drone', 'ms');
  plot(cards[4], 'Số cây quan sát và giới hạn', [...series(d.exp4a_binomial_properties,'N','observed_max_trees',null,'Quan sát'), ...series(d.exp4a_binomial_properties,'N','theory_max_trees',null,'Giới hạn')], 'Số phần tử', 'Số cây');
  plot(cards[4], 'Số liên kết mỗi lần chèn', series(d.exp4a_binomial_properties,'N','avg_links_per_insert',null,'Liên kết / lần chèn'), 'Số phần tử', 'Liên kết');
  plot(cards[5], 'Bậc trung bình của drone pin yếu', series(d.exp4b_battery_awareness,'N','low_batt_avg_degree','weight_model'), 'Số drone', 'Bậc');
  const largest = Math.max(...d.exp4c_fault_recovery.map(row => Number(row.N)));
  const fault = d.exp4c_fault_recovery.filter(row => Number(row.N) === largest);
  plot(cards[5], 'Thời gian khôi phục và chạy lại', [...series(fault,'fail_pct','local_repair_ms',null,'Cục bộ'), ...series(fault,'fail_pct','full_recompute_ms',null,'Chạy lại Prim')], 'Drone hỏng (%)', 'ms');
}
