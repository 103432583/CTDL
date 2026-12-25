import {Scene, drawForest} from './scene.js';
import {renderCharts} from './charts.js';

const byId = id => document.getElementById(id);
const number = (value, digits = 4) => new Intl.NumberFormat('vi-VN', {maximumFractionDigits: digits}).format(value);
const scenes = Object.fromEntries(['demo', 'trace', 'merge', 'fault'].map(name => [name, new Scene(byId(`${name}-canvas`))]));
let traceData = null;
let traceStarted = false;
let benchmarks = null;
let benchmarkStarted = false;
let benchmarkRequest = 0;

if (document.body.hasAttribute('data-presentation')) {
  byId('tab-bench').remove();
  byId('bench').remove();
}
const tabs = [...document.querySelectorAll('[role="tab"]')];
function selectTab(tab) {
  for (const item of tabs) {
    const active = item === tab;
    item.setAttribute('aria-selected', active);
    item.tabIndex = active ? 0 : -1;
    byId(item.getAttribute('aria-controls')).hidden = !active;
  }
  if (tab.id === 'tab-trace') {
    if (!traceStarted) { traceStarted = true; byId('trace-form').requestSubmit(); }
    else if (traceData) drawForest(byId('forest-canvas'), traceData.trace[Number(byId('trace-step').value)].forest);
  }
  if (tab.id === 'tab-bench' && !benchmarkStarted) { benchmarkStarted = true; loadBenchmark(); }
}
for (const tab of tabs) {
  tab.addEventListener('click', () => selectTab(tab));
  tab.addEventListener('keydown', event => {
    const index = tabs.indexOf(tab);
    const indices = {ArrowLeft: (index + tabs.length - 1) % tabs.length, ArrowRight: (index + 1) % tabs.length,
                     Home: 0, End: tabs.length - 1};
    if (event.key in indices) {
      event.preventDefault();
      const target = tabs[indices[event.key]];
      selectTab(target); target.focus();
    }
  });
}
for (const button of document.querySelectorAll('[data-reset]')) {
  button.addEventListener('click', () => scenes[button.dataset.reset.replace('-canvas', '')].reset());
}

function metrics(id, values) {
  const host = byId(id);
  host.replaceChildren(...values.map(([label, value]) => {
    const card = document.createElement('div'); card.className = 'metric';
    const caption = document.createElement('span'); caption.textContent = label;
    const amount = document.createElement('strong'); amount.textContent = value;
    card.append(caption, amount); return card;
  }));
}

function status(id, message, error = false) {
  const element = byId(id);
  element.textContent = message;
  element.toggleAttribute('data-error', error);
}

async function getJSON(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error ?? 'Không thể đọc kết quả.');
  return data;
}

function attachForm(formId, mode, name, show, transform = values => values) {
  const form = byId(formId);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const button = form.querySelector('[type="submit"]');
    const values = Object.fromEntries(new FormData(form));
    button.disabled = true;
    status(`${name}-status`, 'Đang tính…');
    try {
      const request = {mode, ...transform(values)};
      const data = await getJSON('/api/run', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(request)});
      show(data);
      status(`${name}-status`, 'Đã tính xong.');
    } catch (error) {
      status(`${name}-status`, error.message, true);
    } finally {
      button.disabled = false;
    }
  });
}

function showDemo(data) {
  metrics('demo-metrics', [['Drone', number(data.num_vertices, 0)], ['Cạnh đầu vào', number(data.num_edges, 0)],
    ['Tổng trọng số', number(data.total_weight)], ['Thời gian Python', `${number(data.elapsed_ms, 3)} ms`],
    ['Max Hop / Max Deg', `${data.max_hop_depth} / ${data.max_degree}`]]);
  scenes.demo.set(data, {mode:byId('demo-form').elements.color.value});
  metrics('demo-stats', [['Chèn', 'inserts'], ['Lấy min', 'extract_mins'], ['Giảm khóa', 'decrease_keys'],
    ['Hợp nhất', 'unions'], ['Liên kết cây', 'links'], ['Đổi khóa', 'key_swaps'],
    ['So sánh', 'comparisons'], ['Số gốc lớn nhất', 'max_root_list_len']].map(([label, key]) => [label, number(data.stats[key], 0)]));
}
attachForm('demo-form', 'demo', 'demo', showDemo, ({color, ...remaining}) => remaining);
byId('demo-form').elements.color.addEventListener('change', event => {
  scenes.demo.mode = event.target.value;
  scenes.demo.draw();
});

function showTable(host, headers, rows, current = -1) {
  const table = document.createElement('table');
  const top = table.createTHead().insertRow();
  for (const label of headers) {
    const th = document.createElement('th'); th.scope = 'col'; th.textContent = label; top.append(th);
  }
  const body = table.createTBody();
  rows.forEach((row, i) => {
    const tr = body.insertRow();
    if (i === current) tr.className = 'current';
    for (const value of row) tr.insertCell().textContent = value;
  });
  host.replaceChildren(table);
}

function showStep() {
  if (!traceData) return;
  const slider = byId('trace-step');
  const current = Number(slider.value);
  const step = traceData.trace[current];
  const selected = traceData.trace.slice(0, current + 1).filter(item => item.parent_u !== -1);
  const edges = selected.map(item => ({u: item.parent_u, v: item.extracted_u, w: item.edge_weight}));
  const partialWeight = edges.reduce((total, item) => total + item.w, 0);
  metrics('trace-meta', [['Bước', `${current} / ${traceData.trace.length - 1}`],
    ['Đỉnh lấy ra', step.extracted_u < 0 ? '—' : `D${step.extracted_u}`], ['Nút còn trong heap', step.heap_size],
    ['Tổng tạm tính', number(partialWeight)], ['Tổng MST', number(traceData.total_weight)]]);
  byId('trace-description').textContent = current === 0 ? 'Khởi tạo heap. Drone gốc có khóa 0, các đỉnh còn lại có khóa ∞.' :
    `${step.parent_u < 0 ? 'Chưa có cạnh mới.' : `Thêm D${step.parent_u}–D${step.extracted_u} vào MST.`} ${step.decreased.length ? 'Giảm khóa: ' + step.decreased.map(v => `D${v}`).join(', ') + '.' : 'Không có khóa giảm ở bước này.'}`;
  scenes.trace.set(traceData, {edges, base:traceData.graph_edges, mode:'hop'});
  drawForest(byId('forest-canvas'), step.forest);
  byId('step-back').disabled = current === 0;
  byId('step-next').disabled = current === traceData.trace.length - 1;
  showTable(byId('trace-table'), ['Bước', 'Đỉnh lấy ra', 'Cạnh vào MST', 'Trọng số cạnh', 'Nút trong heap', 'Giảm khóa'],
    traceData.trace.map(item => [item.step, item.extracted_u < 0 ? '—' : `D${item.extracted_u}`,
      item.parent_u < 0 ? '—' : `D${item.parent_u}–D${item.extracted_u}`,
      item.parent_u < 0 ? '—' : number(item.edge_weight), item.heap_size,
      item.decreased.map(v => `D${v}`).join(', ') || '—']), current);
}
const traceForm = byId('trace-form');
function syncTraceForm() { traceForm.elements.n.disabled = traceForm.elements.formation.value === 'example6'; }
traceForm.elements.formation.addEventListener('change', syncTraceForm);
syncTraceForm();
attachForm('trace-form', 'trace', 'trace', data => {
  traceData = data;
  const slider = byId('trace-step'); slider.max = data.trace.length - 1; slider.value = 0;
  showStep();
});
byId('trace-step').addEventListener('input', showStep);
byId('step-back').addEventListener('click', () => { byId('trace-step').stepDown(); showStep(); });
byId('step-next').addEventListener('click', () => { byId('trace-step').stepUp(); showStep(); });
new ResizeObserver(() => {
  if (traceData) drawForest(byId('forest-canvas'), traceData.trace[Number(byId('trace-step').value)].forest);
}).observe(byId('forest-wrap'));

attachForm('merge-form', 'merge', 'merge', data => {
  byId('merge-results').hidden = false;
  metrics('merge-metrics', [['Binomial Heap', `${number(data.binomial_ms, 3)} ms`], ['Binary Heap', `${number(data.binary_ms, 3)} ms`],
    ['Tỉ số Binary / Binomial', `${number(data.speedup, 2)}×`], ['Trọng số MST', number(data.total_weight)],
    ['So sánh Binomial', number(data.binomial_comparisons, 0)], ['So sánh Binary', number(data.binary_comparisons, 0)],
    ['UNION Binomial', number(data.binomial_unions, 0)], ['Liên kết cây', number(data.binomial_links, 0)]]);
  scenes.merge.set(data, {mode:'cluster'});
});
attachForm('fault-form', 'fault', 'fault', data => {
  byId('fault-results').hidden = false;
  metrics('fault-metrics', [['Drone hỏng', data.failed_count], ['Cầu nối mới', data.new_bridge_edges_added],
    ['Kết nối tới gốc', `${data.recovered_vertices}/${data.total_drones - data.failed_count}`],
    ['Khôi phục cục bộ', `${number(data.local_repair_ms, 3)} ms`], ['Chạy lại Prim', `${number(data.full_recompute_ms, 3)} ms`],
    ['Trọng số khôi phục', number(data.local_repair_weight)], ['Trọng số Prim', number(data.full_recompute_weight)]]);
  scenes.fault.set(data, {edges:data.repaired_edges, extra:data.new_edges, failed:data.failed_ids});
}, values => ({...values, fail_pct:Number(values.fail_pct) / 100}));

function updateDataset() {
  const key = byId('bench-dataset').value;
  const rows = benchmarks?.datasets[key];
  if (!rows?.length) return;
  const headers = Object.keys(rows[0]);
  showTable(byId('bench-table'), headers, rows.map(row => headers.map(name => row[name])));
  byId('csv-download').href = `/csv/${benchmarks.source}/${key}`;
  byId('csv-download').download = `${key}.csv`;
}

async function loadBenchmark() {
  const request = ++benchmarkRequest;
  const source = byId('bench-source').value;
  status('bench-status', 'Đang đọc dữ liệu…');
  try {
    const response = await getJSON(`/api/benchmark?source=${source}`);
    if (request !== benchmarkRequest) return;
    benchmarks = response;
    const summary = response.summary;
    status('bench-status', source === 'original' ? 'Số liệu đã lưu từ phiên bản C++.' :
      response.meta.quick ? 'Số liệu đo thực tế bằng Python · Cấu hình rút gọn.' : 'Số liệu đo thực tế bằng Python · Cấu hình đầy đủ.');
    metrics('bench-metrics', [['R² của Prim / Binomial', number(summary.exp1_prim_binomial_r2, 6)],
      ['Tỉ số UNION ở cỡ lớn nhất', `${number(summary.exp3a_max_speedup_binomial_vs_binary, 2)}×`],
      ['Tỉ số MST hợp nhất ở cỡ lớn nhất', `${number(summary.exp3b_max_speedup_binomial_vs_binary, 2)}×`]]);
    renderCharts(byId('bench-charts'), response);
    byId('bench-dataset').replaceChildren(...Object.entries(response.titles).map(([key, label]) => new Option(label, key)));
    updateDataset();
  } catch (error) {
    if (request !== benchmarkRequest) return;
    status('bench-status', error.message, true);
    benchmarks = null;
    for (const id of ['bench-metrics', 'bench-charts', 'bench-dataset', 'bench-table']) byId(id).replaceChildren();
    byId('csv-download').removeAttribute('href');
  }
}
byId('bench-source')?.addEventListener('change', loadBenchmark);
byId('bench-dataset')?.addEventListener('change', updateDataset);
byId('demo-form').requestSubmit();
