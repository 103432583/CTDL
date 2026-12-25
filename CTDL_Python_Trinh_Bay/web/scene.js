const COLORS = ['#66e4d4', '#96b7ff', '#ffb666', '#e398d8', '#99e78e', '#f5ec84'];

function canvasContext(canvas, width, height) {
  const ratio = Math.min(devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  return ctx;
}

function depths(count, root, edges) {
  const adjacency = Array.from({length: count}, () => []);
  for (const {u, v} of edges) {
    adjacency[u].push(v);
    adjacency[v].push(u);
  }
  const distance = Array(count).fill(-1);
  if (root < 0 || root >= count) return distance;
  distance[root] = 0;
  const queue = [root];
  for (let i = 0; i < queue.length; i++) {
    const u = queue[i];
    for (const v of adjacency[u]) {
      if (distance[v] < 0) {
        distance[v] = distance[u] + 1;
        queue.push(v);
      }
    }
  }
  return distance;
}

export class Scene {
  constructor(canvas) {
    this.canvas = canvas;
    this.tip = canvas.parentElement.querySelector('.plot-tip');
    this.context = canvas.getContext('2d');
    this.points = [];
    this.projected = [];
    this.mode = 'hop';
    this.reset();
    let previous = null;
    canvas.addEventListener('pointerdown', event => {
      previous = [event.clientX, event.clientY];
      canvas.setPointerCapture(event.pointerId);
      this.tip.hidden = true;
    });
    const stop = () => { previous = null; };
    canvas.addEventListener('pointerup', stop);
    canvas.addEventListener('pointercancel', stop);
    canvas.addEventListener('pointermove', event => {
      if (previous) {
        this.yaw += (event.clientX - previous[0]) * .009;
        this.pitch = Math.max(-1.5, Math.min(1.5, this.pitch + (event.clientY - previous[1]) * .009));
        previous = [event.clientX, event.clientY];
        this.draw();
      } else {
        this.hover(event);
      }
    });
    canvas.addEventListener('pointerleave', () => { this.tip.hidden = true; });
    canvas.addEventListener('wheel', event => {
      if (!this.points.length) return;
      event.preventDefault();
      this.zoom = Math.max(.45, Math.min(3.4, this.zoom * Math.exp(-event.deltaY * .001)));
      this.tip.hidden = true;
      this.draw();
    }, {passive: false});
    new ResizeObserver(() => this.draw()).observe(canvas);
  }

  reset() {
    this.yaw = -.64;
    this.pitch = -.37;
    this.zoom = 1;
    this.draw();
  }

  set(data, {edges = data.mst_edges, extra = [], base = [], failed = [], mode = 'hop'} = {}) {
    this.points = data.drones;
    this.root = data.root_id ?? 0;
    this.edges = edges ?? [];
    this.extra = extra;
    this.base = base;
    this.failed = new Set(failed);
    this.distances = depths(this.points.length, this.root, this.edges);
    this.maxDepth = Math.max(1, ...this.distances);
    this.mode = mode;
    const center = [0, 0, 0];
    for (const p of this.points) {
      center[0] += p.x; center[1] += p.y; center[2] += p.z;
    }
    const length = Math.max(1, this.points.length);
    this.center = center.map(x => x / length);
    this.radius = Math.max(1, ...this.points.map(p => Math.hypot(
      p.x - this.center[0], p.y - this.center[1], p.z - this.center[2])));
    this.tip.hidden = true;
    this.draw();
  }

  draw() {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    if (!w || !h) return;
    const ctx = canvasContext(this.canvas, w, h);
    ctx.fillStyle = '#10283d';
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = '#284658';
    for (let x = 14; x < w; x += 22) for (let y = 14; y < h; y += 22) ctx.fillRect(x, y, 1, 1);
    if (!this.points.length) return;
    const cy = Math.cos(this.yaw), sy = Math.sin(this.yaw);
    const cp = Math.cos(this.pitch), sp = Math.sin(this.pitch);
    const scale = Math.min(w, h) * .4 * this.zoom;
    this.projected = this.points.map(p => {
      const x = (p.x - this.center[0]) / this.radius;
      const y = (p.y - this.center[1]) / this.radius;
      const z = (p.z - this.center[2]) / this.radius;
      const across = x * cy - y * sy;
      const along = x * sy + y * cy;
      const vertical = z * cp - along * sp;
      const depth = along * cp + z * sp;
      const perspective = 3.7 / (3.7 - depth);
      return {x: w / 2 + across * scale * perspective,
              y: h / 2 - vertical * scale * perspective, depth, p};
    });
    const drawEdges = (edges, color, width) => {
      ctx.beginPath();
      for (const {u, v} of edges) {
        const a = this.projected[u], b = this.projected[v];
        if (!a || !b) continue;
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
      }
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.stroke();
    };
    drawEdges(this.base, '#8cacbf38', 1);
    drawEdges(this.edges, this.points.length <= 30 ? '#6bd7e5cb' : '#59bfd58a', this.points.length <= 30 ? 1.9 : 1);
    drawEdges(this.extra, '#86efac', 3);
    const ordered = [...this.projected].sort((a, b) => a.depth - b.depth);
    for (const {x, y, p} of ordered) {
      const root = p.id === this.root;
      const failed = this.failed.has(p.id);
      let color = '#68decf';
      if (this.mode === 'cluster') color = COLORS[p.cluster % COLORS.length];
      if (this.mode === 'battery') color = `hsl(${p.battery * 125},75%,65%)`;
      if (this.mode === 'hop') {
        const d = this.distances[p.id];
        color = d < 0 ? '#8fabc0' : `hsl(${178 + (d / this.maxDepth) * 87},75%,72%)`;
      }
      ctx.fillStyle = root ? '#ffc378' : failed ? '#ff687c' : color;
      const size = root ? 6 : failed ? 5 : this.points.length <= 30 ? 5 : this.points.length <= 500 ? 3 : 2;
      ctx.beginPath();
      ctx.arc(x, y, size, 0, 2 * Math.PI);
      ctx.fill();
      if (this.points.length <= 24 || root) {
        ctx.font = '600 11px system-ui';
        ctx.fillStyle = '#f1f8ff';
        ctx.fillText(`D${p.id}`, x + size + 3, y - 3);
      }
    }
  }

  hover(event) {
    const rect = this.canvas.getBoundingClientRect();
    const x = event.clientX - rect.left, y = event.clientY - rect.top;
    let nearest = null, distance = 11;
    for (const point of this.projected) {
      const d = Math.hypot(point.x - x, point.y - y);
      if (d < distance) { nearest = point.p; distance = d; }
    }
    this.tip.hidden = !nearest;
    if (nearest) {
      const hop = this.distances[nearest.id];
      const state = this.failed.has(nearest.id) ? ' · Hỏng' : '';
      this.tip.textContent = `D${nearest.id} · Pin ${(nearest.battery * 100).toFixed(0)}% · Cụm ${nearest.cluster} · Hop ${hop < 0 ? '—' : hop}${state}`;
      this.tip.style.left = `${Math.max(4, Math.min(x + 10, rect.width - this.tip.offsetWidth - 4))}px`;
      this.tip.style.top = `${Math.min(y + 10, rect.height - this.tip.offsetHeight - 4)}px`;
    }
  }
}

export function drawForest(canvas, roots) {
  const holder = canvas.parentElement;
  const visibleWidth = holder.clientWidth;
  if (!visibleWidth) return;
  let cursor = 0;
  let maxDepth = 0;
  const nodes = [], lines = [];
  function place(data, level) {
    maxDepth = Math.max(maxDepth, level);
    const children = data.children.map(child => place(child, level + 1));
    const x = children.length ? (children[0].x + children.at(-1).x) / 2 : cursor++;
    const node = {x, level, data};
    nodes.push(node);
    for (const child of children) lines.push([node, child]);
    return node;
  }
  for (const root of roots) {
    place(root, 0);
    cursor += .5;
  }
  const w = Math.max(visibleWidth - 1, Math.ceil(cursor * 60 + 20));
  const h = Math.max(holder.clientHeight - 1, maxDepth * 65 + 76);
  canvas.style.width = `${w}px`;
  canvas.style.height = `${h}px`;
  const ctx = canvasContext(canvas, w, h);
  const xPos = x => (w - Math.max(0, cursor - 1.5) * 60) / 2 + x * 60;
  const yPos = y => 42 + y * 63;
  if (!nodes.length) {
    ctx.fillStyle = '#dcecf7'; ctx.font = '15px system-ui'; ctx.textAlign = 'center';
    ctx.fillText('Heap rỗng', w / 2, 48);
    return;
  }
  ctx.lineWidth = 1.5;
  ctx.strokeStyle = '#6da6b0';
  ctx.beginPath();
  for (const [a, b] of lines) {
    ctx.moveTo(xPos(a.x), yPos(a.level));
    ctx.lineTo(xPos(b.x), yPos(b.level));
  }
  ctx.stroke();
  for (const {x, level, data} of nodes) {
    const px = xPos(x), py = yPos(level);
    ctx.beginPath();
    ctx.arc(px, py, 17, 0, Math.PI * 2);
    ctx.fillStyle = level === 0 ? '#6cdac8' : '#254b64';
    ctx.fill();
    ctx.textAlign = 'center';
    ctx.fillStyle = level === 0 ? '#10283d' : '#f5faff';
    ctx.font = 'bold 12px system-ui';
    ctx.fillText(`D${data.id}`, px, py + 4);
    ctx.fillStyle = '#dfedf6';
    ctx.font = '11px system-ui';
    ctx.fillText(data.key === 'inf' ? '∞' : String(data.key), px, py + 32);
  }
}
