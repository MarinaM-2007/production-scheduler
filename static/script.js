// ---------- ВКЛАДКИ ----------
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.tab).classList.add('active');

    if (btn.dataset.tab === 'tab-resources') loadResources();
    if (btn.dataset.tab === 'tab-orders') { loadOrders(); loadProductsDropdown(); }
    if (btn.dataset.tab === 'tab-products') loadProducts();
  });
});


// ---------- УТИЛИТЫ ----------
async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const text = await res.text();
  let data;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const msg = (data && data.error) ? data.error : `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data;
}


// ---------- РЕСУРСЫ ----------
async function loadResources() {
  try {
    const list = await api('/api/resources');
    const tbody = document.getElementById('resources-body');
    tbody.innerHTML = '';
    list.forEach(r => {
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${r.id}</td><td>${r.name}</td>
        <td>${r.is_machine ? 'Станок' : 'Сотрудник'}</td>
        <td><button onclick="delResource(${r.id})">Удалить</button></td>`;
      tbody.appendChild(tr);
    });
  } catch (e) { alert('Ошибка загрузки ресурсов: ' + e.message); }
}

document.getElementById('form-resource').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const name = document.getElementById('res-name').value.trim();
  const is_machine = document.getElementById('res-type').value === 'machine';
  if (!name) return;
  try {
    await api('/api/resources', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({name, is_machine}),
    });
    document.getElementById('res-name').value = '';
    loadResources();
  } catch (e) { alert('Ошибка: ' + e.message); }
});

async function delResource(id) {
  if (!confirm('Удалить ресурс ' + id + '?')) return;
  try { await api('/api/resources/' + id, {method: 'DELETE'}); loadResources(); }
  catch (e) { alert('Ошибка: ' + e.message); }
}


// ---------- ТЕХПРОЦЕССЫ ----------
async function loadProducts() {
  try {
    const list = await api('/api/products');
    const tbody = document.getElementById('products-body');
    tbody.innerHTML = '';
    for (const p of list) {
      let opsText = '';
      try {
        const ops = await api(`/api/products/${p.id}/operations`);
        opsText = ops.map(o => `${o.name}(${o.duration}ч)`).join(', ');
      } catch { opsText = '—'; }
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${p.id}</td><td>${p.name}</td><td>${opsText}</td>
        <td><button onclick="delProduct(${p.id})">Удалить</button></td>`;
      tbody.appendChild(tr);
    }
  } catch (e) { console.error(e); }
}

document.getElementById('form-product').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const name = document.getElementById('prod-name').value.trim();
  const opsText = document.getElementById('prod-ops').value.trim();
  if (!name || !opsText) return;
  const operations = [];
  for (const line of opsText.split('\n')) {
    const t = line.trim();
    if (!t) continue;
    const parts = t.split(':');
    if (parts.length !== 2) { alert('Формат: Название:Длительность, по одной в строке'); return; }
    operations.push({ name: parts[0].trim(), duration: parseInt(parts[1]) });
  }
  try {
    await api('/api/products', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({name, operations}),
    });
    document.getElementById('prod-name').value = '';
    document.getElementById('prod-ops').value = '';
    loadProducts();
  } catch (e) { alert('Ошибка: ' + e.message); }
});

async function delProduct(id) {
  if (!confirm('Удалить техпроцесс ' + id + '?')) return;
  try { await api('/api/products/' + id, {method: 'DELETE'}); loadProducts(); }
  catch (e) { alert('Ошибка: ' + e.message); }
}

async function loadProductsDropdown() {
  try {
    const list = await api('/api/products');
    const sel = document.getElementById('ord-tp');
    sel.innerHTML = '';
    list.forEach(p => {
      const opt = document.createElement('option');
      opt.value = p.id; opt.textContent = `${p.id} — ${p.name}`;
      sel.appendChild(opt);
    });
  } catch (e) { console.error(e); }
}


// ---------- ЗАКАЗЫ ----------
async function loadOrders() {
  try {
    const list = await api('/api/orders');
    const tbody = document.getElementById('orders-body');
    tbody.innerHTML = '';
    list.forEach(o => {
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${o.id}</td>
        <td>${o.date_start}</td>
        <td>${o.deadline}</td>
        <td>${o.fine}</td>
        <td>${o.weight}</td>
        <td>${o.tp_id}</td>
        <td><button onclick="delOrder(${o.id})">Удалить</button></td>`;
      tbody.appendChild(tr);
    });
  } catch (e) { console.error(e); }
}

document.getElementById('form-order').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const date_start = document.getElementById('ord-start').value;
  const deadline = document.getElementById('ord-deadline').value;
  const fine = parseInt(document.getElementById('ord-fine').value);
  const weight = parseInt(document.getElementById('ord-weight').value);
  const tp_id = parseInt(document.getElementById('ord-tp').value);
  if (!date_start || !deadline || !tp_id) { alert('Заполните все поля'); return; }
  try {
    await api('/api/orders', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({date_start, deadline, fine, tp_id, weight}),
    });
    loadOrders();
  } catch (e) { alert('Ошибка: ' + e.message); }
});

async function delOrder(id) {
  if (!confirm('Удалить заказ ' + id + '?')) return;
  try { await api('/api/orders/' + id, {method: 'DELETE'}); loadOrders(); }
  catch (e) { alert('Ошибка: ' + e.message); }
}

document.getElementById('btn-import').addEventListener('click', async () => {
  const fileInput = document.getElementById('csv-file');
  if (!fileInput.files.length) { alert('Выберите файл'); return; }
  const fd = new FormData();
  fd.append('file', fileInput.files[0]);
  try {
    const r = await api('/api/orders/import', {method: 'POST', body: fd});
    document.getElementById('import-result').textContent =
      `Загружено: ${r.loaded}, отклонено: ${r.rejected_count}`;
    loadOrders();
  } catch (e) { alert('Ошибка: ' + e.message); }
});


// ---------- ПЛАНИРОВАНИЕ ----------
let currentSort = { by: 'order_id', order: 'asc' };
let timeline = null;

document.getElementById('form-run').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const btn = document.getElementById('btn-run');
  const status = document.getElementById('run-status');
  btn.disabled = true;
  status.textContent = 'Идёт расчёт...';

  try {
    await api('/api/schedule/run', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        rule: document.getElementById('run-rule').value,
        use_algorithm: document.getElementById('run-use-sa').checked,
        iterations: parseInt(document.getElementById('run-iter').value),
        time_limit: parseFloat(document.getElementById('run-time').value),
      }),
    });
    await loadScheduleTable();
    await loadTimeline();
    await loadStats();
    status.textContent = '';
  } catch (e) {
    status.textContent = '';
    alert('Ошибка расчёта: ' + e.message);
  } finally {
    btn.disabled = false;
  }
});

async function loadScheduleTable() {
  try {
    const rows = await api(`/api/schedule?sort=${currentSort.by}&order=${currentSort.order}`);
    const tbody = document.getElementById('schedule-body');
    tbody.innerHTML = '';
    rows.forEach(r => {
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${r.order_id}</td><td>${r.operation_id}</td>
        <td>${r.worker_id ?? '—'}</td><td>${r.machine_id ?? '—'}</td>
        <td>${r.start_time}</td><td>${r.end_time}</td>`;
      tbody.appendChild(tr);
    });
  } catch (e) { console.error(e); }
}

document.querySelectorAll('th.sortable').forEach(th => {
  th.addEventListener('click', () => {
    const col = th.dataset.sort;
    if (currentSort.by === col) currentSort.order = currentSort.order === 'asc' ? 'desc' : 'asc';
    else { currentSort.by = col; currentSort.order = 'asc'; }
    loadScheduleTable();
  });
});

async function loadTimeline() {
  try {
    const data = await api('/api/schedule/timeline');
    const container = document.getElementById('timeline');
    if (timeline) { timeline.destroy(); timeline = null; }
    const items = new vis.DataSet(data.items);
    const groups = new vis.DataSet(data.groups);
    timeline = new vis.Timeline(container, items, groups, {
      stack: false, zoomable: true, editable: false,
      start: null, end: null,
      format: { minorLabels: { hour: 'HH:mm', day: 'DD.MM' }, majorLabels: { day: 'DD.MM YYYY' } },
    });
  } catch (e) { console.error(e); }
}

async function loadStats() {
  try {
    const s = await api('/api/schedule/stats');
    const loadLines = s.load.map(r => `${r.name}: ${r.load_percent}%`).join(' | ');
    document.getElementById('stats-block').innerHTML = `
      <p><b>Суммарный взвешенный штраф:</b> ${s.total_weighted_fine}</p>
      <p><b>Просроченных заказов:</b> ${s.late_orders} | <b>Макс. просрочка:</b> ${s.max_tardiness_hours} ч</p>
      <p><b>Окончание последней операции:</b> ${s.last_end ?? '—'}</p>
      <p><b>Загрузка ресурсов:</b> ${loadLines}</p>`;
  } catch (e) { console.error(e); }
}

document.getElementById('btn-export').addEventListener('click', () => {
  window.location.href = '/api/schedule/export';
});


// ---------- СТАРТОВАЯ ЗАГРУЗКА ----------
loadResources();
loadProductsDropdown();