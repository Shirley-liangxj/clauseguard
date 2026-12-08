/* ClauseGuard 工作台前端：无框架，hash 路由 + 模板字符串渲染。
   之所以不用 React：这个体量下构建链的成本大于收益，交付物要能零依赖打开。 */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s = '') => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

const state = { me: null, samples: [], reviews: [], stats: null, rules: null, eval: null };
const VERDICT = {
  sign:      { label: '可以签署', desc: '条款整体可接受，没有需要谈判的高风险项', cls: 'tag-low' },
  negotiate: { label: '先谈判再签署', desc: '存在需要改正的高风险条款，建议谈判后签署', cls: 'tag-mid' },
  reject:    { label: '不建议按本文签署', desc: '核心条款严重偏向供应商，建议换供应商或重谈', cls: 'tag-high' },
  insufficient: { label: '材料不足', desc: '缺少判断所需的关键文档，结论不可用', cls: 'tag-neutral' }
};
const SEV = { high: '高', medium: '中', low: '低' };
const SEVCLS = { high: 'high', medium: 'mid', low: 'low' };

// 引用片段来自 PDF/HTML 抽取，常带列表符号与多余空白，展示前清一遍
function cleanQuote(q) {
  let t = (q || '').replace(/^[\s\-—–·•]+/, '').replace(/\s+/g, ' ').trim();
  // 片段可能从句中截断，丢掉开头被切断的半个单词
  if (/^[a-z]/.test(t)) {
    const i = t.indexOf(' ');
    if (i > 0 && i < 14) t = t.slice(i + 1);
  }
  return t;
}

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg; t.classList.add('on');
  clearTimeout(t._t); t._t = setTimeout(() => t.classList.remove('on'), 2400);
}

async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...opts });
  if (r.status === 401) { location.href = 'login'; throw new Error('未登录'); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || '请求失败');
  return data;
}

const fmtTime = ts => {
  const d = new Date(ts * 1000), now = new Date();
  const same = d.toDateString() === now.toDateString();
  const hm = `${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`;
  return same ? `今天 ${hm}` : `${d.getMonth()+1}月${d.getDate()}日 ${hm}`;
};

/* ------------------------------------------------ 路由 */
const routes = { dashboard: renderDashboard, new: renderNew, rules: renderRules, eval: renderEval, settings: renderSettings };

async function route() {
  const h = (location.hash || '#/dashboard').replace(/^#\/?/, '');
  const [name, arg] = h.split('/');
  $$('.side a[data-nav]').forEach(a => a.classList.toggle('on', a.dataset.nav === name));
  $('#side').classList.remove('open');
  try {
    if (name === 'review' && arg) return await renderReview(arg);
    const fn = routes[name] || renderDashboard;
    await fn();
  } catch (e) {
    $('#view').innerHTML = `<div class="empty"><div class="big">!</div>${esc(e.message)}</div>`;
  }
}
window.addEventListener('hashchange', route);

/* ------------------------------------------------ 工作台 */
async function loadList() {
  const d = await api('api/reviews');
  state.reviews = d.reviews; state.stats = d.stats;
}

async function renderDashboard() {
  $('#page-title').textContent = '工作台';
  await loadList();
  const s = state.stats || { reviews: 0, hits: 0, high: 0, avg_score: 0 };
  const rows = state.reviews.map(r => {
    const v = VERDICT[r.verdict] || { label: '—', cls: 'tag-neutral' };
    return `<tr data-id="${r.id}">
      <td><div style="font-weight:500">${esc(r.title)}</div>
          <div class="muted" style="font-size:12px">${esc(r.vendor || '—')} · ${r.source === 'sample' ? '样例' : r.source === 'upload' ? '上传' : '粘贴'}</div></td>
      <td><span class="tag ${v.cls}">${v.label}</span></td>
      <td><b>${r.risk_score}</b><span class="muted"> / 100</span></td>
      <td>${r.total} 条 <span class="tag tag-high" style="margin-left:4px">高 ${r.high}</span></td>
      <td class="muted">${r.mode === 'llm' ? '模型精修' : '关键词'}</td>
      <td class="muted">${fmtTime(r.created_at)}</td>
      <td style="text-align:right"><button class="btn btn-sm btn-ghost" data-del="${r.id}" data-title="${esc(r.title)}">删除</button></td>
    </tr>`;
  }).join('');

  $('#view').innerHTML = `
    <div style="display:flex;align-items:flex-end;gap:16px;margin-bottom:22px">
      <div>
        <div class="muted" style="font-size:12.5px">${new Date().toLocaleDateString('zh-CN', {month:'long', day:'numeric', weekday:'long'})}</div>
        <h1 style="font-size:26px;margin-top:4px">${esc(state.me.name)}，今天要审哪份协议？</h1>
      </div>
      <div style="flex:1"></div>
      <a class="btn btn-primary" href="#/new">＋ 新建审查</a>
    </div>

    <div class="stat-grid">
      <div class="stat"><div class="k">累计审查</div><div class="v">${s.reviews}</div><div class="d">份协议</div></div>
      <div class="stat"><div class="k">累计命中条款</div><div class="v">${s.hits}</div><div class="d">条风险点</div></div>
      <div class="stat"><div class="k">高风险条款</div><div class="v" style="color:var(--high)">${s.high}</div><div class="d">需要优先谈判</div></div>
      <div class="stat"><div class="k">平均风险分</div><div class="v">${s.avg_score}</div><div class="d">满分 100</div></div>
    </div>

    <div class="panel">
      <div class="panel-h"><h3>最近审查</h3><div class="sp"></div>
        <span class="muted" style="font-size:12.5px">点任意一行查看报告</span></div>
      ${state.reviews.length ? `<table class="table"><thead><tr>
        <th>合同</th><th>结论</th><th>风险分</th><th>命中</th><th>模式</th><th>时间</th><th></th>
      </tr></thead><tbody>${rows}</tbody></table>` :
      `<div class="empty"><div class="big">▤</div>还没有审查记录。<a href="#/new" style="color:var(--accent)">审第一份合同 →</a></div>`}
    </div>

    <div class="panel">
      <div class="panel-h"><h3>用样例快速试一下</h3></div>
      <div class="panel-b" style="display:flex;gap:10px;flex-wrap:wrap">
        ${state.samples.map(x => `<button class="chip" data-sample="${x.id}">${esc(x.label)} <span class="muted">· ${x.doc_type_zh}</span></button>`).join('')}
      </div>
    </div>`;

  $$('#view tbody tr').forEach(tr => tr.onclick = e => {
    if (e.target.dataset.del) return;
    location.hash = `#/review/${tr.dataset.id}`;
  });
  $$('#view [data-del]').forEach(b => b.onclick = async e => {
    e.stopPropagation();
    if (!confirm(`删除「${b.dataset.title}」的审查记录？`)) return;
    await api(`api/reviews/${b.dataset.del}`, { method: 'DELETE' });
    toast('已删除'); renderDashboard();
  });
  $$('#view [data-sample]').forEach(b => b.onclick = () => runReview({ sample_id: b.dataset.sample }));
}

/* ------------------------------------------------ 新建审查 */
async function renderNew() {
  $('#page-title').textContent = '新建审查';
  $('#view').innerHTML = `
    <h1 style="font-size:24px;margin-bottom:6px">审查一份新协议</h1>
    <p class="muted" style="margin:0 0 22px">上传文件、粘贴文本，或直接用内置样例。审查大约需要 20 秒。</p>

    <div class="panel"><div class="panel-b">
      <div class="drop" id="drop">
        <div class="big">↑</div>
        <div style="font-size:15px;margin-bottom:4px">把合同拖到这里，或点击选择文件</div>
        <div class="muted" style="font-size:12.5px">支持 .docx / .pdf / .txt · 合同不会离开你的工作区</div>
        <input type="file" id="file" accept=".docx,.pdf,.txt,.md" style="display:none">
        <div id="fname" class="mono" style="margin-top:10px"></div>
      </div>
      <div style="display:flex;gap:10px;margin-top:16px;flex-wrap:wrap">
        ${state.samples.map(x => `<button class="chip" data-sample="${x.id}">${esc(x.label)}</button>`).join('')}
        <button class="chip" id="paste">粘贴文本</button>
      </div>
    </div></div>

    <div class="panel"><div class="panel-h"><h3>审查选项</h3></div><div class="panel-b">
      <label style="display:flex;align-items:center;gap:8px;font-size:13.5px">
        <input type="checkbox" id="refine" checked> 模型精修（去掉误报、补上解释，约 20 秒）
      </label>
      <div class="muted" style="font-size:12px;margin-top:6px">取消勾选则只跑关键词规则，1 秒内出结果，但会包含误报。</div>
    </div></div>

    <div id="progress" style="display:none" class="panel"><div class="panel-b" style="display:flex;gap:12px;align-items:center">
      <span class="spin" style="border-color:#DDD;border-top-color:var(--brand)"></span>
      <span id="progress-text">正在审查…</span>
    </div></div>`;

  const fileInput = $('#file');
  $('#drop').onclick = () => fileInput.click();
  fileInput.onchange = () => { if (fileInput.files[0]) uploadFile(fileInput.files[0]); };
  ['dragover','dragenter'].forEach(ev => $('#drop').addEventListener(ev, e => { e.preventDefault(); $('#drop').classList.add('over'); }));
  ['dragleave','drop'].forEach(ev => $('#drop').addEventListener(ev, e => { e.preventDefault(); $('#drop').classList.remove('over'); }));
  $('#drop').addEventListener('drop', e => { if (e.dataTransfer.files[0]) uploadFile(e.dataTransfer.files[0]); });
  $$('#view [data-sample]').forEach(b => b.onclick = () => runReview({ sample_id: b.dataset.sample }));
  $('#paste').onclick = () => openPaste();
}

function uploadFile(f) {
  const reader = new FileReader();
  reader.onload = () => runReview({ filename: f.name, data_b64: btoa(unescape(encodeURIComponent(reader.result))) });
  reader.readAsBinaryString(f);
}

function openPaste() {
  const m = $('#modal');
  m.innerHTML = `
    <h3 style="font-size:19px;margin-bottom:6px">粘贴合同文本</h3>
    <p class="muted" style="font-size:12.5px">从 Word/PDF 里复制正文即可，建议至少 500 字。</p>
    <div class="field"><textarea id="ptext" rows="12" placeholder="粘贴合同正文…"></textarea></div>
    <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:14px">
      <button class="btn" id="pcancel">取消</button>
      <button class="btn btn-primary" id="pok">开始审查</button>
    </div>`;
  $('#modal-bg').classList.add('on');
  $('#pcancel').onclick = () => $('#modal-bg').classList.remove('on');
  $('#pok').onclick = () => {
    const text = $('#ptext').value.trim();
    if (text.length < 100) return toast('内容太短，至少 100 字');
    $('#modal-bg').classList.remove('on');
    runReview({ text, title: '粘贴的合同' });
  };
}

async function runReview(payload) {
  $('#progress').style.display = 'block';
  const refine = $('#refine') ? $('#refine').checked : true;
  const step = $('#progress-text');
  const timer = setInterval(() => {
    if (step) step.textContent = ['正在识别文档类型…', '正在跑 18 条规则…', '正在让模型复核误报…'][Math.floor(Math.random()*3)];
  }, 2600);
  try {
    const r = await api('api/reviews', { method: 'POST', body: JSON.stringify({ ...payload, refine }) });
    clearInterval(timer);
    await loadList();
    location.hash = `#/review/${r.id}`;
  } catch (e) {
    clearInterval(timer);
    $('#progress').style.display = 'none';
    toast(e.message);
  }
}

/* ------------------------------------------------ 审查报告 */
async function renderReview(id) {
  $('#page-title').textContent = '审查报告';
  const r = await api(`api/reviews/${id}`);
  const rep = r.report || {};
  const v = VERDICT[r.verdict] || { label: '—', desc: '', cls: 'tag-neutral' };
  const findings = rep.findings || [];
  if (!findings.length && !rep.total) {
    $('#view').innerHTML = `<div class="empty"><div class="big">▤</div>
      <p>这份记录没有完整报告数据。</p>
      <a class="btn" href="#/dashboard">返回工作台</a></div>`;
    return;
  }
  const score = r.risk_score || 0;
  const counts = { high: r.high, mid: r.mid, low: r.low };
  const layers = rep.by_layer || [];

  const layerBars = layers.map(L => {
    const c = L.counts || { high: 0, medium: 0, low: 0 };
    const t = Math.max(L.total, 1);
    return `<div class="layerbar">
      <div>${esc(L.name)}</div>
      <div class="track">
        <i class="h" style="width:${(c.high || 0) / t * 100}%"></i>
        <i class="m" style="width:${(c.medium || 0) / t * 100}%"></i>
        <i class="l" style="width:${(c.low || 0) / t * 100}%"></i>
      </div>
      <div class="mono" style="text-align:right">${L.total}</div>
    </div>`;
  }).join('');

  const mustIds = rep.must_talk || [];
  const must = mustIds.map(id => findings.find(f => f.rule_id === id)).filter(Boolean).slice(0, 6);

  const itemsHTML = ['high','medium','low'].map(sev => {
    const list = findings.filter(f => f.severity === sev);
    if (!list.length) return '';
    return `<div style="margin-bottom:6px;font-size:12px;color:var(--muted);letter-spacing:.06em;text-transform:uppercase;margin-top:18px">
        ${SEV[sev]}风险 · ${list.length} 条</div>` +
      list.map(f => `
        <div class="item ${SEVCLS[sev]}">
          <div class="item-h">
            <span class="tag tag-${SEVCLS[sev]}">${SEV[sev]}</span>
            <span class="rid">${esc(f.rule_id)}</span>
            <h4>${esc(f.title)}</h4>
            <div style="flex:1"></div>
            ${mustIds.includes(f.rule_id) ? '<span class="tag tag-brand">必谈</span>' : ''}
          </div>
          <div class="muted" style="font-size:12px">${esc(f.layer_name)} · ${esc(f.subclass_name)}</div>
          <div class="quote">${esc(cleanQuote(f.quote) || '（未截取到原文片段）')}</div>
          <div class="chips" style="margin-bottom:8px">
            ${(f.signals || []).map(s => `<span class="tag tag-neutral">${esc(s)}</span>`).join('')}
          </div>
          <div class="sug"><b>建议：</b>${esc(f.suggestion || '')}</div>
          <div style="margin-top:10px">
            <button class="btn btn-sm btn-ghost" data-bad="${f.rule_id}" data-kind="false_positive">标为误报</button>
          </div>
        </div>`).join('');
  }).join('');

  const dropped = rep.dropped || [];
  const cmpHTML = `
    <div class="cmp">
      <div class="cmp-col">
        <h5>关键词层候选 · ${rep.before_count ?? '—'} 条</h5>
        ${(rep.before_ids || []).map(rid => `<div class="mini"><span class="rid">${esc(rid)}</span></div>`).join('')}
      </div>
      <div class="cmp-col">
        <h5>模型删除的误报 · ${dropped.length} 条</h5>
        ${dropped.length ? dropped.map(d => `<div class="mini drop"><span class="rid">${esc(d.rule_id)}</span>
          <div><div class="why">${esc(d.reason)}</div><div class="muted">${esc((d.quote||'').slice(0,60))}</div></div></div>`).join('')
          : '<div class="muted" style="font-size:12.5px">这次没有删除任何候选。</div>'}
      </div>
    </div>`;

  const textHTML = `<pre class="mono" style="white-space:pre-wrap;max-height:520px;overflow:auto;background:#FAFAF8;border:1px solid var(--line-2);border-radius:8px;padding:14px">${esc((r.text || '').slice(0, 20000))}</pre>`;

  $('#view').innerHTML = `
    <a href="#/dashboard" class="muted" style="font-size:12.5px">← 返回工作台</a>
    <div style="display:flex;align-items:flex-end;gap:14px;margin:10px 0 18px">
      <div>
        <h1 style="font-size:24px">${esc(r.title)}</h1>
        <div class="muted" style="font-size:12.5px;margin-top:4px">
          ${esc(r.vendor || '—')} · ${esc(rep.doc_type_zh || r.doc_type || '')} · ${r.chars} 字 ·
          ${r.mode === 'llm' ? '模型精修' : '关键词模式'} · 耗时 ${((r.elapsed_ms||0)/1000).toFixed(1)}s · ${fmtTime(r.created_at)}
        </div>
      </div>
      <div style="flex:1"></div>
      <button class="btn" id="export">导出 Word</button>
      <button class="btn" id="reopen">重新审查</button>
    </div>

    <div class="verdict">
      <div>
        <span class="tag ${v.cls}">${v.label}</span>
        <h1 style="margin-top:10px">${esc(rep.verdict?.headline || v.label)}</h1>
        <p>${esc(rep.verdict?.reason || v.desc)}</p>
      </div>
      <div class="score">
        <b>${score}</b><span>风险分 / 100</span>
        <div class="bar"><i style="width:${Math.min(score, 100)}%"></i></div>
      </div>
    </div>

    ${rep.doc_type_warning ? `<div class="panel" style="border-color:#E8D3B4;background:#FDF8F0">
      <div class="panel-b" style="font-size:13px;color:#7A5321">⚠ ${esc(rep.doc_type_warning)}</div></div>` : ''}

    <div style="display:grid;grid-template-columns:1.15fr 1fr;gap:18px">
      <div class="panel"><div class="panel-h"><h3>分层分布</h3><div class="sp"></div>
        <span class="muted" style="font-size:12px">高 ${counts.high} · 中 ${counts.mid} · 低 ${counts.low}</span></div>
        <div class="panel-b">${layerBars || '<div class="muted">—</div>'}</div></div>
      <div class="panel"><div class="panel-h"><h3>必谈清单</h3></div>
        <div class="panel-b chips">
          ${must.length ? must.map((f,i) => `<span class="chip">${i+1}. ${esc(f.name || f.title)}</span>`).join('') : '<span class="muted">没有必谈项</span>'}
        </div></div>
    </div>

    <div class="panel">
      <div class="panel-h">
        <div class="tabs" style="margin:0;width:320px">
          <button class="on" data-tab="items">条款明细 ${findings.length}</button>
          <button data-tab="cmp">精修对比</button>
          <button data-tab="raw">原文</button>
        </div>
        <div class="sp"></div>
        <span class="muted" style="font-size:12px">${r.mode === 'llm' ? '模型复核已启用' : '未启用模型复核'}</span>
      </div>
      <div class="panel-b">
        <div data-pane="items">${itemsHTML || '<div class="muted">没有命中条款</div>'}</div>
        <div data-pane="cmp" style="display:none">${cmpHTML}</div>
        <div data-pane="raw" style="display:none">${textHTML}</div>
      </div>
    </div>`;

  $$('#view [data-tab]').forEach(b => b.onclick = () => {
    $$('#view [data-tab]').forEach(x => x.classList.toggle('on', x === b));
    $$('#view [data-pane]').forEach(p => p.style.display = p.dataset.pane === b.dataset.tab ? 'block' : 'none');
  });
  $$('#view [data-bad]').forEach(b => b.onclick = async () => {
    await api('api/badcases', { method: 'POST', body: JSON.stringify({
      review_id: r.id, rule_id: b.dataset.bad, kind: b.dataset.kind, note: '用户在报告页标注'
    })});
    toast('已记入 Badcase，谢谢反馈');
  });
  $('#export').onclick = () => { location.href = `api/reviews/${r.id}/export.docx`; };
  $('#reopen').onclick = () => {
    $('#modal').innerHTML = `<h3 style="font-size:19px">重新审查？</h3>
      <p class="muted" style="font-size:13px">会用当前模型重新跑一遍这份合同，生成一条新记录（旧记录保留）。</p>
      <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:16px">
        <button class="btn" id="mc">取消</button><button class="btn btn-primary" id="mo">开始</button></div>`;
    $('#modal-bg').classList.add('on');
    $('#mc').onclick = () => $('#modal-bg').classList.remove('on');
    $('#mo').onclick = () => { $('#modal-bg').classList.remove('on'); runReview({ text: r.text, title: r.title }); };
  };
}

/* ------------------------------------------------ 规则库 */
async function renderRules() {
  $('#page-title').textContent = '规则库';
  if (!state.rules) state.rules = await api('api/rules');
  const { layers, rules } = state.rules;
  const html = layers.map(L => {
    const list = rules.filter(r => r.layer === L.id);
    return `<div class="panel">
      <div class="panel-h"><h3>${esc(L.name)}</h3>
        <span class="tag tag-neutral">${list.length} 条</span><div class="sp"></div>
        <span class="muted" style="font-size:12px">${esc(L.desc)}</span></div>
      <div class="panel-b" style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
        ${list.map(r => `<div class="item ${SEVCLS[r.severity]||r.severity}" style="margin:0">
          <div class="item-h"><span class="tag tag-${SEVCLS[r.severity]||r.severity}">${SEV[r.severity]}</span>
            <span class="rid">${esc(r.id)}</span><h4>${esc(r.title)}</h4></div>
          <div class="muted" style="font-size:12px">判断问题：${esc(r.question)}</div>
          <div class="sug" style="margin-top:6px"><b>理想条款：</b>${esc(r.ideal)}</div>
        </div>`).join('')}
      </div></div>`;
  }).join('');
  $('#view').innerHTML = `<h1 style="font-size:24px;margin-bottom:6px">规则库</h1>
    <p class="muted" style="margin:0 0 20px">18 条规则按 4 个审查层组织。每条规则都有判断问题与理想条款，这是产品的"专业知识"沉淀。</p>${html}`;
}

/* ------------------------------------------------ 评测 */
async function renderEval() {
  $('#page-title').textContent = '评测与 Badcase';
  const [ev, bc] = await Promise.all([api('api/eval'), api('api/badcases')]);
  if (!ev.available) {
    $('#view').innerHTML = `<div class="empty"><div class="big">◎</div>还没有评测报告，先运行 <span class="mono">python -m src.eval</span></div>`;
    return;
  }
  const k = ev.stages.keyword, l = ev.stages.llm;
  const card = (name, m, color) => `<div class="stat"><div class="k">${name}</div>
    <div class="v" style="color:${color}">${(m.f1*100).toFixed(1)}<span style="font-size:14px">%</span></div>
    <div class="d">P ${(m.precision*100).toFixed(1)}% · R ${(m.recall*100).toFixed(1)}% · F1</div></div>`;
  const rows = (ev.records || []).map(rec => `<tr>
    <td>${esc(rec.contract_id || rec.doc || rec.name || '—')}</td>
    <td>${(rec.ground_truth || rec.gold || []).length}</td>
    <td>${(rec.before?.tp || []).length}</td>
    <td>${(rec.before?.fn || []).length} → ${(rec.after?.fn || []).length}</td>
    <td>${(rec.after?.fp || []).length}</td>
  </tr>`).join('');

  $('#view').innerHTML = `
    <h1 style="font-size:24px;margin-bottom:6px">评测与 Badcase</h1>
    <p class="muted" style="margin:0 0 20px">金标集：${(ev.records||[]).length} 份逐条标注合同、${(ev.records||[]).reduce((a,r)=>a+((r.ground_truth||r.gold||[]).length),0)} 条规则级标准答案。样本量小，呈现的是趋势而不是"准确率 99%"。</p>
    <div class="stat-grid">
      ${card('关键词层 F1', k, 'var(--muted)')}
      ${card('精修后 F1', l, 'var(--ok)')}
      <div class="stat"><div class="k">漏报变化</div><div class="v">${k.fn} → ${l.fn}</div><div class="d">条</div></div>
      <div class="stat"><div class="k">误报变化</div><div class="v">${k.fp} → ${l.fp}</div><div class="d">条</div></div>
    </div>

    <div class="panel"><div class="panel-h"><h3>逐份结果</h3></div>
      <table class="table"><thead><tr><th>合同</th><th>金标</th><th>命中</th><th>漏报 前→后</th><th>误报</th></tr></thead>
      <tbody>${rows}</tbody></table></div>

    <div class="panel"><div class="panel-h"><h3>Badcase 记录</h3><div class="sp"></div>
      <span class="muted" style="font-size:12px">用户在报告页标注的错例</span></div>
      ${bc.badcases.length ? `<table class="table"><thead><tr><th>合同</th><th>条款</th><th>类型</th><th>备注</th><th>时间</th></tr></thead>
        <tbody>${bc.badcases.map(b => `<tr><td>${esc(b.title || '—')}</td><td class="mono">${esc(b.rule_id)}</td>
          <td>${b.kind === 'miss' ? '漏报' : '误报'}</td><td class="muted">${esc(b.note)}</td><td class="muted">${fmtTime(b.created_at)}</td></tr>`).join('')}</tbody></table>`
        : '<div class="empty" style="padding:32px">还没有 Badcase 记录。在报告页把错误命中的条款标为误报即可。</div>'}
    </div>`;
}

/* ------------------------------------------------ 设置 */
async function renderSettings() {
  $('#page-title').textContent = '设置';
  const u = state.me;
  $('#view').innerHTML = `
    <h1 style="font-size:24px;margin-bottom:20px">设置</h1>
    <div class="panel"><div class="panel-h"><h3>账号</h3></div><div class="panel-b">
      <div style="display:grid;grid-template-columns:120px 1fr;gap:10px;font-size:13.5px">
        <div class="muted">名字</div><div>${esc(u.name)}</div>
        <div class="muted">邮箱</div><div>${esc(u.email)}</div>
        <div class="muted">公司</div><div>${esc(u.company || '—')}</div>
        <div class="muted">角色</div><div>${esc(u.role || '—')}</div>
      </div>
    </div></div>

    <div class="panel"><div class="panel-h"><h3>审查引擎</h3></div><div class="panel-b" style="font-size:13.5px">
      <div style="display:flex;gap:8px;align-items:center">
        <span class="tag ${state.llm ? 'tag-low' : 'tag-neutral'}">${state.llm ? '模型已连接' : '仅关键词模式'}</span>
        <span class="muted">${state.llm ? '精修可用，模型：' + esc(state.model) : '未配置模型 Key，精修会退化为关键词模式'}</span>
      </div>
      <p class="muted" style="font-size:12.5px;margin:10px 0 0">模型只做三件事：保留/删除候选、给理由、在原文里定位证据。所有判断都能回到规则库。</p>
    </div></div>

    <div class="panel"><div class="panel-h"><h3>数据</h3></div><div class="panel-b">
      <button class="btn" id="logout2">退出登录</button>
    </div></div>`;
  $('#logout2').onclick = logout;
}

/* ------------------------------------------------ 启动 */
async function logout() {
  await api('api/auth/logout', { method: 'POST' }).catch(() => {});
  location.href = 'login';
}

async function boot() {
  try {
    const me = await api('api/me');
    state.me = me.user; state.llm = me.llm; state.model = me.model;
    state.samples = (await api('api/samples')).samples;
    $('#avatar').textContent = (state.me.name || '?').slice(0, 1);
    $('#uname').textContent = state.me.name;
    $('#ucomp').textContent = state.me.company || state.me.email;
    const tag = $('#llm-tag');
    tag.style.display = 'inline-flex';
    tag.textContent = me.llm ? '模型已连接' : '仅关键词模式';
    tag.className = 'tag ' + (me.llm ? 'tag-low' : 'tag-neutral');
    $('#btn-logout').onclick = logout;
    await route();
  } catch (e) {
    location.href = 'login';
  }
}
boot();
