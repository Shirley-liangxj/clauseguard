/* 澄雾 Clarity 工作台前端：无框架，hash 路由 + 模板字符串渲染。
   之所以不用 React：这个体量下构建链的成本大于收益，交付物要能零依赖打开。 */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s = '') => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

const state = { me: null, samples: [], reviews: [], stats: null, rules: null, eval: null,
  prefs: { default_mode: 'fast', remind_days: 60 } };
// 结论码与文案必须与 src/verdict.py 的 _VERDICT 一致（tests/test_label_consistency.py 会比对）。
// 之前这里只有 sign/negotiate/reject/insufficient 四码，缺少 pass/caution，
// 于是“风险较低”“风险可控”的合同在列表和报告页会显示成“—”。
const VERDICT = {
  pass:         { label: '风险较低', desc: '条款整体可接受，没有需要专门谈判的高风险项', cls: 'tag-low' },
  caution:      { label: '风险可控，可签署', desc: '无高风险项，但中风险条款建议留存清单、续约时一并谈', cls: 'tag-low' },
  negotiate:    { label: '有保留签署', desc: '先拿到供应商对高风险条款的书面让步，再签', cls: 'tag-mid' },
  reject:       { label: '不建议按现文本签署', desc: '核心条款严重偏向供应商，先书面谈判，谈不动则暂缓采购', cls: 'tag-high' },
  insufficient: { label: '未出签署结论', desc: '上传的不是采购主协议（客户协议/MSA），先补齐文档', cls: 'tag-neutral' }
};
const SEV = { high: '高', medium: '中', low: '低' };
const SEVCLS = { high: 'high', medium: 'mid', low: 'low' };
// 合同状态机（与 src/store.py 的 REVIEW_TRANSITIONS 一致）：open → negotiating → signed。
const RSTATUS = {
  open:        { label: '待处理', cls: 'tag-neutral' },
  negotiating: { label: '谈判中', cls: 'tag-mid' },
  signed:      { label: '已签署', cls: 'tag-low' },
};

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

/* 台账角标：有多少份合同进了提醒窗口。
   只读 /api/ledger 的 due 列表，不额外加接口；失败就静默不显示，不打断页面。 */
async function paintLedgerBadge() {
  const a = $('.side a[data-nav="ledger"]');
  if (!a) return;
  a.querySelector('.badge-n')?.remove();
  try {
    const led = await api(`api/ledger?horizon=${state.prefs.remind_days}`);
    const n = (led.due || []).length;
    if (!n) return;
    const b = document.createElement('span');
    b.className = 'badge-n';
    b.textContent = n;
    b.title = `${n} 份合同在 ${state.prefs.remind_days} 天内到期或已过期`;
    a.appendChild(b);
  } catch (e) { /* 角标是锦上添花，失败不打扰 */ }
}

/* ------------------------------------------------ 路由 */
const routes = { dashboard: renderDashboard, ledger: renderLedger, new: renderNew, rules: renderRules, eval: renderEval, settings: renderSettings, pricing: renderPricing };

async function route() {
  const h = (location.hash || '#/dashboard').replace(/^#\/?/, '');
  const [name, arg] = h.split('/');
  const prog = $('#progress');
  if (prog) prog.style.display = 'none';
  $$('.side a[data-nav]').forEach(a => a.classList.toggle('on', a.dataset.nav === name));
  $('#side').classList.remove('open');
  try {
    if (name === 'review' && arg) return await renderReview(arg);
    const fn = routes[name] || renderDashboard;
    await fn();
    paintLedgerBadge();
    // 页面内已有 h1 时，顶栏不再重复同一标题
    const t = $('#page-title');
    if (t && $('#view .view-h1')) t.textContent = '';
  } catch (e) {
    $('#view').innerHTML = `<div class="empty"><div class="big">!</div>${esc(e.message)}</div>`;
  }
}
document.addEventListener('click', (e) => {
  const a = e.target.closest && e.target.closest('a[data-rule]');
  if (a) state.ruleFocus = a.dataset.rule;
});
window.addEventListener('hashchange', route);

/* ------------------------------------------------ 工作台 */
async function loadList() {
  const d = await api('api/reviews');
  state.reviews = d.reviews; state.stats = d.stats;
}

const dash = { q: '', verdict: '' };

async function renderDashboard() {
  $('#page-title').textContent = '工作台';
  await loadList();
  const s = state.stats || { reviews: 0, hits: 0, high: 0, avg_score: 0 };
  const led = await api(`api/ledger?horizon=${state.prefs.remind_days}`).catch(() => null);
  const ls = (led && led.stats) || {};
  const rows = (led && led.rows) || [];
  // 「今天该做什么」：只放能从数据里算出来、且点一下就能处理的事，凑不满就明说没有
  const soon = rows.filter(x => x.days_left !== null && x.days_left <= 60)
                   .sort((a, b) => a.days_left - b.days_left);
  const overdueN = soon.filter(x => x.days_left < 0).length;
  const needTalk = rows.filter(x => (x.status || 'open') !== 'signed' &&
                                     ['reject', 'negotiate'].includes(x.verdict));
  const noDue = rows.filter(x => x.days_left === null);
  const todos = [];
  if (soon.length) todos.push({ ico: '⏰', t: `${soon.length} 份合同 60 天内到期`,
    d: overdueN ? `其中 ${overdueN} 份已过期，得决定续签、重谈还是换供应商`
                : '续约前先比对去年版本，重点看涨价与自动续费条款',
    cta: '去台账处理', href: '#/ledger' });
  if (needTalk.length) todos.push({ ico: '🖊', t: `${needTalk.length} 份已审查但还没谈完`,
    d: '结论是「不建议直接签」，但状态还停在待处理',
    cta: '看必谈清单', href: `#/review/${needTalk[0].id}` });
  if (noDue.length) todos.push({ ico: '📅', t: `${noDue.length} 份合同缺到期日`,
    d: '没有到期日就没有提醒，台账也就驱动不了动作',
    cta: '补到期日', href: '#/ledger' });
  const rnTodo = rows.filter(x => x.renewal && ['renegotiate', 'prepare_switch'].includes(x.renewal.code));
  if (rnTodo.length) todos.push({ ico: '⚖', t: `${rnTodo.length} 份合同的续约建议是「先谈 / 备选后再续」`,
    d: rnTodo.filter(x => x.renewal.code === 'prepare_switch').length
       ? '其中已过期且高风险条款多的，直接按现文本续会重复上一年的问题'
       : '按现文本直接续签等于把上一年的问题再签一年',
    cta: '看台账', href: '#/ledger' });
  if (!todos.length) todos.push({ ico: '✓', t: '今天没有到期或待决的合同',
    d: '可以新建一次审查，或给已有合同补上到期日', cta: '新建审查', href: '#/new' });
  const todoN = todos[0].ico === '✓' ? 0 : todos.length;
  const todoPanel = `<div class="panel" style="border-color:#DCE6EF">
      <div class="panel-h"><h3>今天该做什么</h3><div class="sp"></div>
        <span class="muted" style="font-size:12.5px">按到期日与待决状态自动排序</span></div>
      <div class="panel-b">
        ${todos.map((x, i) => `<div style="display:flex;align-items:center;gap:12px;padding:10px 0;${i ? 'border-top:1px solid var(--line,#EEF1F4)' : ''}">
          <span style="font-size:18px;width:24px;text-align:center">${x.ico}</span>
          <div style="flex:1"><b style="font-size:14px">${esc(x.t)}</b>
            <div class="muted" style="font-size:12.5px;margin-top:2px">${esc(x.d)}</div></div>
          <a class="btn" href="${x.href}" style="white-space:nowrap">${esc(x.cta)}</a>
        </div>`).join('')}
        ${ls.amount_total ? `<div class="muted" style="font-size:12px;margin-top:10px">本年已录合同金额合计 ¥${ls.amount_total.toLocaleString('zh-CN')}（${ls.contracts} 份，其中 ${ls.no_due || 0} 份无到期日）</div>` : ''}
      </div></div>`;
  const all = state.reviews;

  // 两个能纯前端算出来的图：结论分布（环形）+ 近 7 天审查量（柱）。
  // 数据全部来自 api/reviews 的返回，不造数；没有记录时显示空态而不是 0 值图。
  const VORDER = ['reject', 'negotiate', 'caution', 'pass', 'insufficient'];
  const VCOLOR = { reject: 'var(--high)', negotiate: 'var(--mid)', caution: 'var(--low)', pass: '#A9B4C9', insufficient: '#D5DBE6' };
  const vc = {}; all.forEach(r => { const k = r.verdict || 'insufficient'; vc[k] = (vc[k] || 0) + 1; });
  const vTotal = all.length || 1;
  let acc = 0;
  const stops = VORDER.filter(k => vc[k]).map(k => {
    const p = vc[k] / vTotal * 100, s = `${VCOLOR[k]} ${acc}% ${acc + p}%`; acc += p; return s;
  }).join(',');
  const donutBg = stops ? `conic-gradient(${stops})` : 'conic-gradient(#E6EAF2 0 100%)';
  const legend = VORDER.filter(k => vc[k]).map(k =>
    `<div class="lg-row"><span class="lg-dot" style="background:${VCOLOR[k]}"></span>
      <span class="lg-name">${esc((VERDICT[k] || {}).label || k)}</span>
      <span class="lg-num">${vc[k]}</span></div>`).join('');
  const days = [...Array(7)].map((_, i) => {
    const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - (6 - i));
    const end = d.getTime() / 1000 + 86400;
    return { d, n: all.filter(r => r.created_at >= d.getTime() / 1000 && r.created_at < end).length };
  });
  const dMax = Math.max(1, ...days.map(x => x.n));
  const bars = days.map(x => `<div class="bar-col" title="${x.d.getMonth() + 1}/${x.d.getDate()} · ${x.n} 份">
      <div class="bar" style="height:${Math.max(4, x.n / dMax * 100)}%;${x.n ? '' : 'opacity:.25'}"></div>
      <div class="bar-x">${x.d.getMonth() + 1}/${x.d.getDate()}</div></div>`).join('');
  const insightPanel = `<div class="insight-grid">
      <div class="panel">
        <div class="panel-h"><h3>结论分布</h3><div class="sp"></div>
          <span class="muted" style="font-size:12.5px">共 ${all.length} 份</span></div>
        <div class="panel-b" style="display:flex;align-items:center;gap:26px">
          ${all.length ? `<div class="donut" style="${donutBg}"><div class="donut-hole">
              <b>${all.length}</b><span>份报告</span></div></div>
            <div class="legend">${legend}</div>`
            : `<div class="empty" style="padding:24px 0;flex:1">还没有报告，<a href="#/new" style="color:var(--accent)">先审一份 →</a></div>`}
        </div>
      </div>
      <div class="panel">
        <div class="panel-h"><h3>近 7 天审查量</h3><div class="sp"></div>
          <span class="muted" style="font-size:12.5px">今天 ${days[6].n} 份</span></div>
        <div class="panel-b"><div class="bars">${bars}</div></div>
      </div>
    </div>`;

  const verdictOpts = [['', '全部结论'], ...Object.entries(VERDICT).map(([k, v]) => [k, v.label])]
    .map(([k, label]) => `<option value="${k}"${dash.verdict === k ? ' selected' : ''}>${esc(label)}</option>`).join('');

  $('#view').innerHTML = `
    <div style="display:flex;align-items:flex-end;gap:16px;margin-bottom:22px">
      <div>
        <div class="muted" style="font-size:12.5px">${new Date().toLocaleDateString('zh-CN', {month:'long', day:'numeric', weekday:'long'})}</div>
        <h1 style="font-size:26px;margin-top:4px">${esc(state.me.name)}，今天有 ${todoN} 件事要处理</h1>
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

    ${insightPanel}

    ${todoPanel}

    <div class="panel">
      <div class="panel-h"><h3>最近审查</h3><div class="sp"></div>
        <span class="muted" style="font-size:12.5px">点任意一行查看报告</span></div>
      <div class="panel-b" style="padding-bottom:2px">
        <div class="dash-tools">
          <input id="rev-q" type="search" placeholder="搜索合同名 / 供应商" value="${esc(dash.q)}" aria-label="搜索合同">
          <select id="rev-verdict" aria-label="按结论筛选">${verdictOpts}</select>
          <span class="muted" id="rev-count" style="font-size:12.5px"></span>
        </div>
      </div>
      <table class="table" id="rev-table"><thead><tr>
        <th>合同</th><th>状态</th><th>结论</th><th>风险分</th><th>命中</th><th>模式</th><th>时间</th><th></th>
      </tr></thead><tbody id="rev-body"></tbody></table>
      <div id="rev-empty"></div>
    </div>

    <div class="panel">
      <div class="panel-h"><h3>用样例快速试一下</h3></div>
      <div class="panel-b" style="display:flex;gap:10px;flex-wrap:wrap">
        ${state.samples.map(x => `<button class="chip" data-sample="${x.id}">${esc(x.label)} <span class="muted">· ${x.doc_type_zh}</span></button>`).join('')}
      </div>
    </div>`;

  const tbody = $('#rev-body');
  const table = $('#rev-table');
  const emptyBox = $('#rev-empty');

  const rowHTML = r => {
    const v = VERDICT[r.verdict] || { label: '—', cls: 'tag-neutral' };
    const st = RSTATUS[r.status] || RSTATUS.open;
    return `<tr data-id="${r.id}">
      <td><div style="font-weight:500">${esc(r.title)}</div>
          <div class="muted" style="font-size:12px">${esc(r.vendor || '—')} · ${r.source === 'sample' ? '样例' : r.source === 'upload' ? '上传' : '粘贴'}</div></td>
      <td><span class="tag ${st.cls}">${st.label}</span></td>
      <td><span class="tag ${v.cls}">${v.label}</span></td>
      <td><b>${r.risk_score}</b><span class="muted"> / 100</span></td>
      <td>${r.total} 条 <span class="tag tag-high" style="margin-left:4px">高 ${r.high}</span></td>
      <td class="muted">${r.mode === 'llm' ? '模型精修' : '关键词'}</td>
      <td class="muted">${fmtTime(r.created_at)}</td>
      <td style="text-align:right"><button class="btn btn-sm btn-ghost" data-del="${r.id}" data-title="${esc(r.title)}">删除</button></td>
    </tr>`;
  };

  const paint = () => {
    const q = dash.q.trim().toLowerCase();
    const list = all.filter(r => {
      const hay = `${r.title || ''} ${r.vendor || ''}`.toLowerCase();
      return (!q || hay.includes(q)) && (!dash.verdict || r.verdict === dash.verdict);
    });
    $('#rev-count').textContent = `当前筛选 ${list.length} 份 / 共 ${all.length} 份`;
    if (!all.length) {
      table.style.display = 'none';
      emptyBox.innerHTML = `<div class="empty"><div class="big">▤</div>还没有审查记录。<a href="#/new" style="color:var(--accent)">审第一份合同 →</a></div>`;
      return;
    }
    table.style.display = '';
    emptyBox.innerHTML = list.length ? '' : `<div class="empty" style="padding:26px"><div class="big">⌕</div>没有匹配的合同，换个关键词或结论筛选。</div>`;
    tbody.innerHTML = list.map(rowHTML).join('');
    $$('#rev-body tr').forEach(tr => tr.onclick = e => {
      if (e.target.dataset.del) return;
      location.hash = `#/review/${tr.dataset.id}`;
    });
    $$('#rev-body [data-del]').forEach(b => b.onclick = async e => {
      e.stopPropagation();
      if (!confirm(`删除「${b.dataset.title}」的审查记录？`)) return;
      await api(`api/reviews/${b.dataset.del}`, { method: 'DELETE' });
      toast('已删除'); renderDashboard();
    });
  };

  $('#rev-q').oninput = e => { dash.q = e.target.value; paint(); };
  $('#rev-verdict').onchange = e => { dash.verdict = e.target.value; paint(); };
  paint();

  $$('#view [data-sample]').forEach(b => b.onclick = () => runReview({ sample_id: b.dataset.sample }));
}

/* ------------------------------------------------ 新建审查（三步向导） */
/* 竞品共识：审查前先确认「谁在审、审多深」。向导把配置显式化：
   01 选来源 → 02 确认立场与深度 → 03 运行。 */
const wiz = { step: 1, payload: null, srcLabel: '', refine: true };
// 默认档位来自「设置」里的审查偏好（refine=精修，fast=快速）

const WIZ_STEPS = ['选择来源', '确认审查配置', '出报告'];

function wizBar() {
  return `<div class="wiz">${WIZ_STEPS.map((t, i) => `
    <div class="wz ${wiz.step === i + 1 ? 'on' : wiz.step > i + 1 ? 'done' : ''}">
      <span class="n">${wiz.step > i + 1 ? '✓' : i + 1}</span>${t}</div>`).join('')}</div>`;
}

async function renderNew() {
  $('#page-title').textContent = '新建审查';
  wiz.step = 1; wiz.payload = null; wiz.srcLabel = '';
  wiz.refine = (state.prefs.default_mode || 'fast') === 'refine';
  renderNewStep1();
}

function renderNewStep1() {
  $('#view').innerHTML = `
  <div class="new-grid">
    <div class="new-main">
      <h1 class="view-h1">审查一份新协议</h1>
      <p class="view-sub">先选来源：上传文件、粘贴文本，或直接用内置样例。</p>
      ${wizBar()}
      <div class="panel"><div class="panel-b">
        <div class="srcsel">
          <div class="src" id="src-upload">
            <div class="big">📄</div><h5>上传文件</h5><p>.docx / .pdf / .txt</p>
          </div>
          <div class="src" id="src-paste">
            <div class="big">✎</div><h5>粘贴文本</h5><p>从 Word / PDF 复制正文</p>
          </div>
          <div class="src" id="src-sample">
            <div class="big">▤</div><h5>用内置样例</h5><p>Zoom / Asana / Microsoft</p>
          </div>
        </div>
        <input type="file" id="file" accept=".docx,.pdf,.txt,.md" style="display:none">
        <div id="samples" style="display:none;margin-top:14px" class="chips">
          ${state.samples.map(x => `<button class="chip" data-sample="${x.id}">${esc(x.label)} <span class="muted">· ${x.doc_type_zh}</span></button>`).join('')}
        </div>
      </div></div>
      <div class="panel"><div class="panel-h"><h3>继续看最近的合同</h3><div class="sp"></div>
        <a href="#/dashboard" class="muted" style="font-size:12px">全部 →</a></div>
        <div class="panel-b" id="recent-picks"><div class="muted" style="font-size:12.5px">加载中…</div></div>
      </div>
    </div>
    <aside class="new-side">
      <div class="panel"><div class="panel-h"><h3>这份协议会被怎么检查</h3></div>
        <div class="panel-b" id="new-checklist"><div class="muted" style="font-size:12.5px">加载规则清单…</div></div>
      </div>
      <div class="panel"><div class="panel-h"><h3>审查边界</h3></div>
        <div class="panel-b" style="font-size:12.5px;color:var(--ink-2);line-height:1.85">
          只看采购方（买方）视角；只做条款初筛，不替代律师意见。<br>
          识别不到《客户协议/MSA》《DPA》等关键文件时会直接告警，而不是硬给结论。
        </div>
      </div>
    </aside>
  </div>`;
  loadNewChecklist();
  loadRecentPicks();
  $('#src-upload').onclick = () => $('#file').click();
  $('#src-paste').onclick = () => openPaste();
  $('#src-sample').onclick = () => { $('#samples').style.display = 'flex'; };
  $('#file').onchange = e => {
    const f = e.target.files[0];
    if (f) uploadFile(f);
  };
  $$('#view [data-sample]').forEach(b => b.onclick = () => {
    const s = state.samples.find(x => x.id === b.dataset.sample);
    stashSource({ sample_id: b.dataset.sample }, s ? s.label : b.dataset.sample);
  });
}

async function loadRecentPicks() {
  const box = $('#recent-picks');
  if (!box) return;
  try {
    if (!state.reviews) {
      const d = await api('api/reviews');
      state.reviews = d.reviews || d || [];
    }
    const rs = (state.reviews || []).slice(0, 3);
    if (!rs.length) { box.innerHTML = '<div class="muted" style="font-size:12.5px">还没有审查记录，先选一份样例试试。</div>'; return; }
    box.innerHTML = rs.map(r => `<a class="recent-row" href="#/review/${r.id}">
      <div style="min-width:0;flex:1"><div class="recent-t">${esc(r.title)}</div>
        <div class="recent-m">${esc(r.vendor || '—')} · ${fmtTime(r.created_at)}</div></div>
      <span class="recent-s"><b>${r.high ?? 0}</b><span class="recent-s2">高/${r.total ?? 0} 条</span></span></a>`).join('');
  } catch (e) { box.innerHTML = ''; }
}

async function loadNewChecklist() {
  const box = $('#new-checklist');
  if (!box) return;
  try {
    if (!state.rules) state.rules = await api('api/rules');
    const { layers, rules } = state.rules;
    box.innerHTML = layers.map(L => {
      const n = rules.filter(r => r.layer === L.id).length;
      return `<div class="chk-row">
        <div class="chk-ico">${esc(L.id)}</div>
        <div style="min-width:0">
          <div class="chk-t">${esc(L.name)} <span class="muted">${n} 条</span></div>
          <div class="chk-d">${esc(L.desc || '')}</div>
        </div></div>`;
    }).join('') + `<div class="chk-foot">共 ${rules.length} 条规则 · 每条都给原文引用与建议改法</div>`;
  } catch (e) {
    box.innerHTML = '<div class="muted" style="font-size:12.5px">规则清单加载失败</div>';
  }
}

function stashSource(payload, label) {
  wiz.payload = payload; wiz.srcLabel = label;
  wiz.step = 2;
  renderNewStep2();
}

function renderNewStep2() {
  const chars = wiz.payload && wiz.payload.text ? wiz.payload.text.length :
                (wiz.payload && wiz.payload.filename ? '待解析' : '样例全文');
  $('#view').innerHTML = `
  <div class="new-grid">
    <div class="new-main">
      <h1 class="view-h1">确认审查配置</h1>
      <p class="view-sub">来源：<b>${esc(wiz.srcLabel)}</b></p>
      ${wizBar()}
      <div class="panel"><div class="panel-h"><h3>审查立场</h3></div>
        <div class="panel-b">
          <div class="optcard">
            <div class="opt on">
              <h5>采购方（买方）</h5><p>盯自动续约、责任上限、数据训练权、单方变更——买方最容易吃亏的条款。本工具固定站在采购方立场。</p>
            </div>
            <div class="opt" style="opacity:.5;cursor:not-allowed">
              <h5>供应商视角 <span class="tag tag-neutral" style="margin-left:6px">未开放</span></h5><p>反向视角：审我方发出的协议会不会吓跑买方。</p>
            </div>
          </div>
        </div></div>
      <div class="panel"><div class="panel-h"><h3>审查深度</h3></div>
        <div class="panel-b">
          <div class="optcard">
            <div class="opt ${wiz.refine ? '' : 'on'}" data-depth="fast">
              <h5>快速 · 关键词规则</h5><p>18 条规则全量跑，1 秒出结果。会包含误报，适合快速摸底。</p>
            </div>
            <div class="opt ${wiz.refine ? 'on' : ''}" data-depth="standard">
              <h5>标准 · 模型精修</h5><p>规则跑完后再由模型复核：删误报、补解释、定位证据。约 20 秒。</p>
            </div>
          </div>
        </div></div>
      <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:16px">
        <button class="btn" id="wz-back">← 上一步</button>
        <button class="btn btn-primary btn-lg" id="wz-go">开始审查</button>
      </div>
    </div>
    <aside class="new-side">
      <div class="panel"><div class="panel-h"><h3>本次审查</h3></div>
        <div class="panel-b">
          <div class="kv"><span>来源</span><b>${esc(wiz.srcLabel)}</b></div>
          <div class="kv"><span>字数</span><b>${chars}</b></div>
          <div class="kv"><span>规则</span><b>18 条 · 4 层</b></div>
          <div class="kv"><span>模式</span><b id="pv-mode">${wiz.refine ? '模型精修' : '关键词规则'}</b></div>
          <div class="kv"><span>预计</span><b id="pv-eta">${wiz.refine ? '约 20 秒' : '约 1 秒'}</b></div>
        </div>
      </div>
      <div class="panel"><div class="panel-h"><h3>你会拿到</h3></div>
        <div class="panel-b" style="font-size:12.5px;color:var(--ink-2);line-height:1.9">
          ① 签署结论与风险分<br>② 按 4 层分布的风险条<br>③ 每条条款的原文、问题、建议改法、市场基准<br>④ 必谈清单 + 可导出的谈判邮件
        </div>
      </div>
    </aside>
  </div>`;
  $$('#view [data-depth]').forEach(el => el.onclick = () => {
    wiz.refine = el.dataset.depth === 'standard';
    $$('#view [data-depth]').forEach(x => x.classList.toggle('on', x === el));
    const m = $('#pv-mode'), e2 = $('#pv-eta');
    if (m) m.textContent = wiz.refine ? '模型精修' : '关键词规则';
    if (e2) e2.textContent = wiz.refine ? '约 20 秒' : '约 1 秒';
  });
  $('#wz-back').onclick = () => { wiz.step = 1; renderNewStep1(); };
  $('#wz-go').onclick = () => runReview(wiz.payload);
}

function uploadFile(f) {
  const reader = new FileReader();
  reader.onload = () => stashSource({ filename: f.name, data_b64: btoa(unescape(encodeURIComponent(reader.result))) }, f.name);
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
      <button class="btn btn-primary" id="pok">继续</button>
    </div>`;
  $('#modal-bg').classList.add('on');
  $('#pcancel').onclick = () => $('#modal-bg').classList.remove('on');
  $('#pok').onclick = () => {
    const text = $('#ptext').value.trim();
    if (text.length < 100) return toast('内容太短，至少 100 字');
    $('#modal-bg').classList.remove('on');
    stashSource({ text, title: '粘贴的合同' }, '粘贴文本');
  };
}

async function runReview(payload) {
  $('#progress').style.display = 'flex';
  const refine = (typeof wiz !== 'undefined' && wiz && wiz.refine !== undefined) ? wiz.refine
               : ($('#refine') ? $('#refine').checked : true);
  const step = $('#progress-text');
  const timer = setInterval(() => {
    if (step) step.textContent = ['正在识别文档类型…', '正在跑 18 条规则…', '正在让模型复核误报…'][Math.floor(Math.random()*3)];
  }, 2600);
  try {
    const r = await api('api/reviews', { method: 'POST', body: JSON.stringify({ ...payload, refine }) });
    clearInterval(timer);
    $('#progress').style.display = 'none';
    await loadList();
    location.hash = `#/review/${r.id}`;
  } catch (e) {
    clearInterval(timer);
    $('#progress').style.display = 'none';
    $('#progress-text').textContent = '正在审查…';
    toast(e.message);
  }
}

/* ------------------------------------------------ 审查报告 */
async function loadCompare(r) {
  const box = $('#review-compare');
  if (!box) return;
  try {
    const d = await api(`api/reviews/${r.id}/compare`);
    if (!d.available) return;
    const p = d.previous, c = d.current;
    const delta = k => {
      const a = p[k] || 0, b = c[k] || 0;
      return a === b ? `${a} 条` : `${a} → ${b} 条`;
    };
    const chips = ids => ids.map(x => `<span class="chip">${esc(x)}</span>`).join(' ');
    box.innerHTML = `<div class="cmp-banner">
      <div class="cmp-head"><b>上一版对比</b>
        <span class="muted">上一版审查于 ${fmtTime(p.created_at)} · 风险分 ${p.risk_score} → ${c.risk_score}</span></div>
      <div class="cmp-grid">
        <span>高风险 ${delta('high')}</span>
        <span>中风险 ${delta('mid')}</span>
        <span>低风险 ${delta('low')}</span>
        <span>命中 ${delta('total')}</span>
      </div>
      ${(d.resolved || []).length
        ? `<div class="cmp-note">这一版不再命中（上一版有、这一版没有）：${chips(d.resolved)}</div>`
        : '<div class="cmp-note muted">两版保留的条款一致，没有消失的命中。</div>'}
      ${(d.added || []).length ? `<div class="cmp-note">这一版新增：${chips(d.added)}</div>` : ''}
    </div>`;
  } catch (e) { /* 对比是增强信息，加载失败不影响报告阅读 */ }
}

// P-01 一页纸决策摘要：只用已有字段做映射（灯=verdict，条目=高/中危 + 缺失必备条款），不新造数字。
function onePagerHTML(rep) {
  const v = rep.verdict || {};
  // 五个真实 code：漏 pass/caution 会把"可以签"显示成"材料不足"（Reviewer 13:43 P0）
  const light = { pass: 'green', caution: 'green', negotiate: 'amber', reject: 'red', insufficient: 'grey' }[v.code] || 'grey';
  // 文案以服务端 report.verdict.label 为准（ToS / 订单表 / DPA 各有自己的说法），
  // 前端映射只在老数据没有 label 时兜底。
  const verdictText = (v.label || '').trim() || ({ pass: '绿 · 可以签', caution: '绿 · 可以签，但请留意中风险',
    negotiate: '黄 · 先谈再签', reject: '红 · 不建议按现文本签', insufficient: '灰 · 未出签署结论' }[v.code] || '灰 · 未出签署结论');
  const miss = (rep.completeness || []).filter(c => c.status === 'missing')
    .map(c => ({ sev: c.severity || 'medium', clause: '全文', quote: c.evidence || '全文未找到对应条款',
                 sug: c.advice || '', why: c.why || '采购方基线要求' }));
  const found = (rep.findings || []).filter(f => f.severity === 'high' || f.severity === 'medium')
    .map(f => ({ sev: f.severity, clause: (f.locator && f.locator.clause) || '未编号',
                 quote: (f.quote || '').slice(0, 160), sug: f.suggestion || '',
                 why: `${f.severity === 'high' ? '高风险' : '中风险'} · ${f.layer_name || f.layer || ''}${(f.matched_signals || [])[0] ? ' · 命中「' + f.matched_signals[0] + '」' : ''}` }));
  const rank = { high: 0, medium: 1, low: 2 };
  const all = miss.concat(found).sort((a, b) => rank[a.sev] - rank[b.sev]);
  const show = all.slice(0, 5);
  const lightText = verdictText;
  const head = light === 'grey'
    ? (show.length
        ? `${verdictText}，以下 ${show.length} 条风险供核对` + (v.code === 'insufficient' && rep.doc_type !== 'user-tos' ? '（补齐材料后再定结论）' : '')
        : `${verdictText}，未扫到风险条款`)
    : verdictText + (show.length ? `，${show.length} 条先改` : '，没有必须改的条款');
  const rows = show.map(it => `<tr>
      <td class="op-loc">${esc(it.clause)}</td>
      <td class="op-q">${esc(it.quote)}</td>
      <td class="op-s">${esc(it.sug)}</td>
      <td class="op-w">${esc(it.why)}</td></tr>`).join('');
  return `<div class="one-pager light-${light}">
    <div class="op-h"><span class="op-light"></span><b>${esc(head)}</b>
      <span class="muted op-note">只回答四件事：能不能签 / 改哪几条 / 怎么改 / 依据在哪（明细见下）</span></div>
    ${show.length ? `<table class="op-t"><thead><tr><th>定位</th><th>原文（节选）</th><th>建议改法</th><th>依据</th></tr></thead>
      <tbody>${rows}</tbody></table>` : '<div class="muted" style="font-size:13px">未发现必须修改的条款。</div>'}
    ${all.length > show.length ? `<div class="muted" style="font-size:12px;margin-top:6px">另有 ${(all.slice(5).filter(x => x.sev === 'high').length ? all.slice(5).filter(x => x.sev === 'high').length + ' 条高风险、' : '') + (all.slice(5).filter(x => x.sev === 'medium').length ? all.slice(5).filter(x => x.sev === 'medium').length + ' 条中风险' : '') || '若干条'}未展开，见下方明细。</div>` : ''}
  </div>`;
}

async function renderReview(id, shareToken = null) {
  const readonly = !!shareToken;
  $('#page-title').textContent = readonly ? '审查报告（只读分享）' : '审查报告';
  const r = readonly ? await api(`/api/share/${shareToken}`) : await api(`api/reviews/${id}`);
  const rep = r.report || {};
  const v = VERDICT[r.verdict] || { label: '—', desc: '', cls: 'tag-neutral' };
  const findings = rep.findings || [];
  const comp = rep.completeness || [];
  const csum = rep.completeness_summary || {};
  if (!findings.length && !rep.total) {
    $('#view').innerHTML = `<div class="empty"><div class="big">▤</div>
      <p>这份记录没有完整报告数据。</p>
      <a class="btn" href="#/dashboard">返回工作台</a></div>`;
    return;
  }
  const score = r.risk_score || 0;
  const counts = { high: r.high, mid: r.mid, low: r.low };
  const layers = rep.by_layer || [];
  const rst = RSTATUS[r.status] || RSTATUS.open;
  const advance = readonly ? null : r.status === 'open' ? { to: 'negotiating', label: '标记为谈判中' }
    : r.status === 'negotiating' ? { to: 'signed', label: '标记为已签署' } : null;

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
  const itemStatus = {};
  (r.items || []).forEach(it => { if (it.kept) itemStatus[it.rule_id] = it.status || 'open'; });
  const ST = {
    open:      { label: '待处理', cls: 'tag-neutral' },
    accepted:  { label: '✓ 已采纳建议', cls: 'tag-low' },
    flagged:   { label: '⏸ 挂起待法务', cls: 'tag-mid' },
    dismissed: { label: '✕ 已标为误报', cls: 'tag-high' },
  };

  const itemsHTML = ['high','medium','low'].map(sev => {
    const list = findings.filter(f => f.severity === sev && itemStatus[f.rule_id] !== 'dismissed');
    const dismissedCount = findings.filter(f => f.severity === sev && itemStatus[f.rule_id] === 'dismissed').length;
    if (!list.length && !dismissedCount) return '';
    return `<div style="margin-bottom:6px;font-size:12px;color:var(--muted);letter-spacing:.06em;text-transform:uppercase;margin-top:18px">
        ${SEV[sev]}风险 · ${list.length} 条${dismissedCount ? `<span style="margin-left:8px">（${dismissedCount} 条已标为误报，已收起）</span>` : ''}</div>` +
      list.map(f => `
        <div class="item ${SEVCLS[sev]}" id="f-${esc(f.rule_id)}">
          <div class="item-h">
            <span class="tag tag-${SEVCLS[sev]}">${SEV[sev]}</span>
            <a class="rid ridlink" href="#/rules" data-rule="${esc(f.rule_id)}" title="查看这条规则的判据卡">${esc(f.rule_id)}</a>
            <h4>${esc(f.name || f.title)}</h4>
            <div style="flex:1"></div>
            ${mustIds.includes(f.rule_id) ? '<span class="tag tag-brand">必谈</span>' : ''}
          </div>
          <div class="muted" style="font-size:12px">${esc(f.layer_name)} · ${esc(f.subclass_name)}</div>
          ${f.locator && f.locator.clause ? `<div class="locator">${esc(f.locator.clause)}</div>` : ''}
          <div class="quote">${esc(cleanQuote(f.quote) || '（未截取到原文片段）')}</div>
          <div class="chips" style="margin-bottom:8px">
            ${(f.signals || []).map(s => `<span class="tag tag-neutral">${esc(s)}</span>`).join('')}
          </div>
          <div class="sug"><b>建议：</b>${esc(f.suggestion || '')}</div>
          ${f.market ? `<div class="mkt"><b>市场基准</b>${esc(f.market)}</div>` : ''}
            ${readonly ? '' : `<div class="acts" data-rid="${esc(f.rule_id)}">
            <button class="btn btn-sm ${itemStatus[f.rule_id] === 'accepted' ? 'btn-primary' : ''}" data-st="accepted">✓ 采纳建议</button>
            <button class="btn btn-sm ${itemStatus[f.rule_id] === 'flagged' ? 'btn-accent' : ''}" data-st="flagged">⏸ 挂起待法务</button>
            <button class="btn btn-sm btn-ghost" data-st="dismissed">✕ 标为误报</button>
            ${itemStatus[f.rule_id] && itemStatus[f.rule_id] !== 'open' ? `<span class="tag ${ST[itemStatus[f.rule_id]].cls} st-tag">${ST[itemStatus[f.rule_id]].label}</span>` : ''}
          </div>`}
        </div>`).join('');
  }).join('');

  // 三栏：条款目录 / 条款正文 / 侧栏。目录用 data-goto + scrollIntoView，
  // 不能用 href="#f-R01"，否则会触发 hash 路由把整页重渲染。
  const tocHTML = ['high', 'medium', 'low'].map(sev => {
    const list = findings.filter(f => f.severity === sev && itemStatus[f.rule_id] !== 'dismissed');
    if (!list.length) return '';
    return `<div class="toc-g"><span class="toc-gt">${SEV[sev]}风险 · ${list.length}</span>
      ${list.map(f => `<button class="toc-i" data-goto="f-${esc(f.rule_id)}">
        <span class="toc-dot ${SEVCLS[sev]}"></span>
        <span class="toc-n">${esc(f.name || f.title)}</span>
        ${mustIds.includes(f.rule_id) ? '<span class="toc-m">必谈</span>' : ''}</button>`).join('')}
    </div>`;
  }).join('');
  const doneN = Object.keys(itemStatus).filter(k => itemStatus[k] && itemStatus[k] !== 'open').length;
  const railHTML = `<div class="rail-card">
      <div class="rail-h">处置进度</div>
      <div class="rail-bar"><i style="width:${doneN / Math.max(findings.length, 1) * 100}%"></i></div>
      <div class="muted" style="font-size:12px;margin-top:7px">${doneN} / ${findings.length} 条已处理</div>
    </div>
    <div class="rail-card">
      <div class="rail-h">怎么读这份报告</div>
      <div class="rail-tip">① 先看结论：这份能不能签<br>② 逐条只核对「原文引用」那一段<br>③ 只对「必谈」项去和对方谈</div>
    </div>
    <div class="rail-card">
      <div class="rail-h">边界</div>
      <div class="rail-tip">${esc(rep.disclaimer || '条款初筛，不构成法律意见；签署前请执业律师复核。')}</div>
    </div>`;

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
          <div><div class="why">${esc(d.reason)}</div><div class="muted">${esc((d.quote||'').slice(0,60))}</div></div>
          ${readonly ? '' : `<button class="btn btn-sm" data-restore="${esc(d.rule_id)}">放回报告</button>`}</div>`).join('')
          : '<div class="muted" style="font-size:12.5px">这次没有删除任何候选。</div>'}
      </div>
    </div>`;

  const textHTML = `<pre class="mono" style="white-space:pre-wrap;max-height:520px;overflow:auto;background:#FAFAF8;border:1px solid var(--line-2);border-radius:8px;padding:14px">${esc((r.text || '').slice(0, 20000))}</pre>`;

  $('#view').innerHTML = `
    ${readonly ? '<a href="/" class="muted" style="font-size:12.5px">← 返回首页</a>'
               : '<a href="#/dashboard" class="muted" style="font-size:12.5px">← 返回工作台</a>'}
    <div class="stance"><span>⚖︎</span><div><b>本报告站在采购方 / 使用方立场。</b>
      默认把条款往「对我方风险更低」的方向判：同一个条款，换成供应商视角结论会反过来。
      报告只做条款初筛，不构成法律意见；签署前请执业律师复核。</div></div>
    ${onePagerHTML(rep)}
    <div class="rep-head">
      <div class="rep-title">
        <h1>${esc(r.title)}</h1>
        <div class="rep-meta">
          ${esc(r.vendor || '—')} · ${esc(rep.doc_type_zh || r.doc_type || '')} · ${r.chars} 字 ·
          ${r.mode === 'llm' ? '模型精修' : '关键词模式'}${rep.llm_skip === 'disabled' ? '（精修已停用）' : ''} · 耗时 ${((r.elapsed_ms||0)/1000).toFixed(1)}s · ${fmtTime(r.created_at)}
          <span class="tag ${rst.cls}" id="contract-status" title="合同状态">合同状态：${rst.label}</span>
        </div>
      </div>
      <div class="rep-actions">
        ${advance ? `<button class="btn" id="advance">${advance.label}</button>` : ''}
        ${readonly ? '' : '<button class="btn" id="share">复制分享链接</button>'}
        <button class="btn" id="pdf">导出 PDF</button>
        ${readonly ? '' : `<button class="btn" id="export">导出 Word</button>
        <button class="btn btn-accent" id="mail">✉ 生成谈判邮件</button>
        <button class="btn" id="reopen">重新审查</button>`}
      </div>
    </div>

    <div id="review-compare"></div>

    ${readonly ? '' : `<div class="panel" style="margin-bottom:18px">
      <div class="panel-h"><h3>到期与金额</h3><div class="sp"></div>
        <span class="muted" style="font-size:12px">设了到期日，工作台和台账会在 90 天内提醒你续约/重谈</span></div>
      <div class="panel-b" style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
        <label style="font-size:13px">到期日 <input type="date" id="due-date" value="${esc(r.due_date || '')}"></label>
        <label style="font-size:13px">金额 <input type="number" id="due-amount" min="0" step="0.01" placeholder="可空" style="width:150px" value="${r.amount == null ? '' : r.amount}"></label>
        <button class="btn" id="due-save">保存</button>
        <span class="muted" id="due-hint" style="font-size:12.5px">${r.due_date ? `当前：${esc(r.due_date)}${r.amount != null ? ` · ${r.amount}` : ''}` : '还没设到期日'}</span>
      </div>
    </div>`}

    <div class="verdict">
      <div>
        <span class="eyebrow-light">审查结论</span>
        <h1 style="margin-top:8px">${esc(rep.verdict?.headline || v.label)}</h1>
        <p>${esc(rep.verdict?.reason || v.desc)}</p>
        <p class="muted" style="font-size:12px;margin-top:8px">${esc(rep.disclaimer || '本报告为条款初筛结果，不构成法律意见；签署前请由执业律师复核。')}</p>
      </div>
      <div class="score">
        <b>${score}</b><span>风险分 / 100</span>
        <div class="bar"><i style="width:${Math.min(score, 100)}%"></i></div>
      </div>
    </div>

    <div class="trace">
      <span><b>${esc(rep.doc_type_zh || '类型未判定')}</b></span>
      <span>全文 ${Number(rep.chars || 0).toLocaleString()} 字</span>
      <span>规则命中 <b>${findings.length + (rep.dropped_count ?? (rep.dropped || []).length)}</b> 条${(rep.dropped_count ?? (rep.dropped || []).length) ? ` → 过滤 ${rep.dropped_count ?? (rep.dropped || []).length} 条 → 保留 <b>${findings.length}</b> 条` : ''}</span>
      <span>用时 ${rep.elapsed_ms != null ? rep.elapsed_ms + ' ms' : '—'}</span>
      <span>${r.mode === 'llm' ? '规则档 + 模型复核' : '仅规则档'}</span>
      <span class="trace-note">这些数字是本次审查的原始过程记录，用于核对结论怎么来的</span>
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

    ${comp.length ? `<div class="panel">
      <div class="panel-h"><h3>${r.doc_type === 'dpa' ? 'DPA 数据条款核查' : '完整性核查'}</h3><div class="sp"></div>
        <span class="muted" style="font-size:12px">${csum.unsupported ? '本份不适用（见下）' : `${r.doc_type === 'dpa' ? '数据条款' : '必备条款'} ${csum.required_present ?? 0}/${csum.required_total ?? 0} ${r.doc_type === 'dpa' ? '项' : '类'} · 问题 ${csum.risk_count ?? 0} 项`}</span></div>
      <div class="panel-b">${comp.map(it => `<div style="display:flex;gap:10px;padding:8px 0;border-bottom:1px solid #EFEAE2">
        <span style="width:14px;color:${it.status === 'present' ? '#2E7D4F' : (it.status === 'missing' || it.status === 'mismatch' || it.status === 'asymmetric' ? '#B4552A' : '#8A8378')}">${it.status === 'present' ? '✓' : (it.status === 'missing' || it.status === 'mismatch' || it.status === 'asymmetric' ? '✗' : '—')}</span>
        <div style="flex:1"><b style="font-weight:600;font-size:13.5px">${esc(it.name)}</b>
          ${it.status !== 'present' ? `<div class="muted" style="font-size:12.5px;line-height:1.6">${esc(it.why || '')}${it.evidence ? ` · ${esc(it.evidence)}` : ''}</div>` : ''}</div>
        <span class="tag tag-neutral" style="height:20px">${esc(it.rule_id)}</span></div>`).join('')}
        <div class="muted" style="font-size:12px;margin-top:10px">${r.doc_type === 'dpa' ? 'DPA 只审数据条款：价格、续期、SLA 不在本文档内，主协议请另行上传。' : ''}完整性核查独立于上面的风险分：风险条款扫到几条，与「合同该有的条款有没有」是两件事。这一路是<b>启发式、仅中文、未做人工评测</b>——它给的是复核线索，不是结论。</div>
      </div></div>` : ''}

    ${(rep.business_terms && rep.business_terms.items) ? `<div class="panel">
      <div class="panel-h"><h3>商务要素</h3><div class="sp"></div>
        <span class="muted" style="font-size:12px">已约定 ${rep.business_terms.found_count}/${rep.business_terms.total} 项 · 只报是否约定</span></div>
      <div class="panel-b">
        <table style="width:100%;border-collapse:collapse;font-size:13.5px">
          <tr class="muted" style="font-size:12px"><th style="text-align:left;padding:6px 8px">要素</th><th style="text-align:left;padding:6px 8px">是否约定</th><th style="text-align:left;padding:6px 8px">原文 / 提示</th></tr>
          ${rep.business_terms.items.map(it => `<tr style="border-top:1px solid #EFEAE2">
            <td style="padding:7px 8px;font-weight:600">${esc(it.name)}</td>
            <td style="padding:7px 8px;color:${it.found ? (it.conflict || it.auto_renew === false ? '#B4552A' : '#2E7D4F') : '#B4552A'}">${it.found ? (it.conflict ? '两处相反' : (it.auto_renew === false ? '明确不自动续' : (it.auto_renew === true ? '自动续约' : '已约定'))) : '未约定'}</td>
            <td style="padding:7px 8px;color:${it.found ? '#1A1A1A' : '#8A8378'}">${esc(it.value || it.note)}</td></tr>`).join('')}
        </table>
        <div class="muted" style="font-size:12px;margin-top:10px">${esc(rep.business_terms.scope)}</div>
      </div></div>` : ''}

    <div class="panel">
      <div class="panel-h">
        <div class="tabs" style="margin:0;width:320px">
          <button class="on" data-tab="items">条款明细 ${findings.length}</button>
          <button data-tab="cmp">精修对比</button>
          <button data-tab="raw">原文</button>
        </div>
        <div class="sp"></div>
        <span class="muted" style="font-size:12px">${r.mode === 'llm' ? '模型复核已启用' : (rep.llm_skip === 'disabled' ? '精修已停用（额度不足），当前为关键词档' : rep.llm_skip === 'failed' ? '精修调用失败，已回退关键词档' : '未启用模型复核')}</span>
      </div>
      <div class="panel-b">
        <div data-pane="items" class="rep3">
          <aside class="toc">
            <div class="toc-h">条款目录 <span>${findings.length}</span></div>
            ${tocHTML || '<div class="muted" style="font-size:12.5px">没有命中条款</div>'}
          </aside>
          <div class="rep3-main">${itemsHTML || '<div class="muted">没有命中条款</div>'}</div>
          <aside class="rail">${railHTML}</aside>
        </div>
        <div data-pane="cmp" style="display:none">${cmpHTML}</div>
        <div data-pane="raw" style="display:none">${textHTML}</div>
      </div>
    </div>`;

  $$('#view .toc-i').forEach(b => b.onclick = () => {
    const el = document.getElementById(b.dataset.goto);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  $$('#view [data-tab]').forEach(b => b.onclick = () => {
    $$('#view [data-tab]').forEach(x => x.classList.toggle('on', x === b));
    $$('#view [data-pane]').forEach(p => p.style.display = p.dataset.pane === b.dataset.tab ? 'block' : 'none');
  });
  $('#pdf').onclick = () => window.print();
  if (!readonly) loadCompare(r);

  if (!readonly) {
  $$('#view .acts [data-st]').forEach(b => b.onclick = async () => {
    const rid = b.closest('.acts').dataset.rid, st = b.dataset.st;
    try {
      await api(`api/reviews/${r.id}/items/${rid}/status`, { method: 'PUT', body: JSON.stringify({ status: st }) });
      toast(st === 'dismissed' ? '已标为误报，并记入 Badcase' : st === 'accepted' ? '已采纳建议' : '已挂起待法务');
      renderReview(id);
    } catch (e) { toast(e.message); }
  });
  const dueSave = $('#due-save');
  if (dueSave) dueSave.onclick = async () => {
    try {
      const d = $('#due-date').value;
      const a = $('#due-amount').value;
      const out = await api(`api/reviews/${r.id}/due`, {
        method: 'PUT',
        body: JSON.stringify({ due_date: d, amount: a === '' ? null : Number(a) }),
      });
      toast(out.days_left == null ? '已保存' : out.days_left < 0
        ? `已保存（已过期 ${-out.days_left} 天）` : `已保存，还有 ${out.days_left} 天到期`);
      renderReview(id);
    } catch (e) { toast(e.message); }
  };
  if (advance) $('#advance').onclick = async () => {
    try {
      await api(`api/reviews/${r.id}/status`, { method: 'PUT', body: JSON.stringify({ status: advance.to }) });
      toast(advance.to === 'signed' ? '已标记为签署（终态）' : '已采纳审查结论');
      renderReview(id);
    } catch (e) { toast(e.message); }
  };
  $('#mail').onclick = () => openNegotiationMail(r, findings, mustIds, itemStatus);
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
  $('#share').onclick = async () => {
    try {
      const s = await api(`api/reviews/${r.id}/share`, { method: 'POST' });
      const url = `${location.origin}${s.url}`;
      try { await navigator.clipboard.writeText(url); }
      catch { window.prompt('复制只读分享链接', url); }
      toast('只读分享链接已复制');
    } catch (e) { toast(e.message); }
  };
  }
}

/* ------------------------------------------------ 谈判邮件（goHeather 的 Finalize 思路） */
function openNegotiationMail(r, findings, mustIds, itemStatus) {
  const picks = mustIds
    .map(id => findings.find(f => f.rule_id === id))
    .filter(Boolean)
    .filter(f => itemStatus[f.rule_id] !== 'dismissed');
  if (!picks.length) { toast('没有需要谈判的条款'); return; }

  const lines = picks.map((f, i) => {
    const q = cleanQuote(f.quote);
    let s = `${i + 1}. 【${f.rule_id} ${f.title}】\n   原文：${q ? '「' + q.slice(0, 120) + (q.length > 120 ? '…' : '') + '」' : '（见合同对应条款）'}\n`;
    s += `   我方建议：${f.suggestion || ''}\n`;
    if (f.market) s += `   市场参考：${f.market}\n`;
    return s;
  }).join('\n');

  const body = `您好：

我们在正式签署前对《${r.title}》（${r.vendor || '贵方'}服务协议）做了条款梳理，以下 ${picks.length} 项条款建议在签署前修订：

${lines}

如贵方确认按上述方向修订（或提供修订稿），我方可以按原计划推进签署流程。如有其他方式能同时达成双方目标的写法，也欢迎提出。

顺祝商祺
${state.me.name}${state.me.company ? ' · ' + state.me.company : ''}
（本邮件由澄雾条款审查生成初稿，正式发出前建议由法务复核）`;

  const m = $('#modal');
  m.innerHTML = `
    <h3 style="font-size:19px;margin-bottom:4px">谈判邮件初稿</h3>
    <p class="muted" style="font-size:12.5px">基于必谈清单生成，已按你采纳/挂起的处理状态过滤。可直接编辑后复制。</p>
    <div class="field"><textarea id="mailtext" rows="16" style="font-size:12.5px;line-height:1.7">${esc(body)}</textarea></div>
    <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:10px">
      <button class="btn" id="mclose">关闭</button>
      <button class="btn btn-primary" id="mcopy">复制全文</button>
    </div>`;
  $('#modal-bg').classList.add('on');
  $('#mclose').onclick = () => $('#modal-bg').classList.remove('on');
  $('#mcopy').onclick = async () => {
    try { await navigator.clipboard.writeText($('#mailtext').value); toast('已复制到剪贴板'); }
    catch { $('#mailtext').select(); document.execCommand('copy'); toast('已复制'); }
  };
}

/* ------------------------------------------------ 规则库 */
async function renderRules() {
  $('#page-title').textContent = '规则库';
  if (!state.rules) state.rules = await api('api/rules');
  state.playbook = await api('api/rules/settings');
  const pb = state.playbook;
  const off = new Set(pb.disabled || []);
  const { layers, rules } = state.rules;

  const card = r => `<details class="rcard ${SEVCLS[r.severity]||r.severity}" ${r.severity==='high'?'open':''}>
    <summary class="rsum">
      <span class="rsev"></span><span class="rid">${esc(r.id)}</span>
      <span class="rtitle">${esc(r.title)}</span>
      <span class="tag tag-neutral">${esc(layers.find(L=>L.id===r.layer)?.name.replace('层','')||r.layer)}</span>
      <span class="sp"></span>
      <label class="rsw" title="关掉后，这条不再出现在报出清单里"><input type="checkbox" data-rid="${esc(r.id)}" ${off.has(r.id)?'':'checked'}> 报</label>
      <span class="muted" style="font-size:12px">${esc(SEV[r.severity]||'')}</span>
      <span class="rchev">▾</span>
    </summary>
    <div class="rbody">
      <div class="rq"><b>判断问题</b>${esc(r.question)}</div>
      ${r.ideal?`<div class="rq"><b>理想条款</b>${esc(r.ideal)}</div>`:''}
      ${r.example?`<div class="rex"><b>典型原文</b><span class="ex">${esc(r.example)}</span></div>`:''}
      ${r.counter?`<div class="rq"><b>对方怎么写</b>${esc(r.counter)}</div>`:''}
      ${r.market?`<div class="rq"><b>市场基准</b>${esc(r.market)}</div>`:''}
      ${r.playbook?`<div class="rpb"><b>可以这样谈</b>${esc(r.playbook)}</div>`:''}
      <div class="muted" style="font-size:11.5px;margin-top:10px">命中信号 ${r.signals||0} 个 · 默认建议：${esc(r.suggestion||'—')}</div>
    </div>
  </details>`;

  const bands = layers.map(L => `<div class="rband"><div class="rb-h">
      <h3>${esc(L.name)}</h3><span class="tag tag-neutral">${rules.filter(r=>r.layer===L.id).length} 条</span>
      <div class="sp"></div><span class="muted" style="font-size:12px">${esc(L.desc)}</span></div>
      <div class="rlist">${rules.filter(r=>r.layer===L.id).map(card).join('')}</div></div>`).join('');

  $('#view').innerHTML = `
    <h1 class="view-h1">规则库 · 判据卡</h1>
    <p class="view-sub">18 条规则按 4 个审查层组织。每条卡里除了“判断什么 / 什么算好”，还写了对方为什么这么写、以及一句可以直接抄进谈判邮件的话。</p>
    <div class="layer-nav" style="margin-bottom:6px">
      <input id="rq" class="rsearch" placeholder="搜条款、关键词，例如：续约 / 涨价 / 数据">
    </div>
    ${bands}
    <div class="pbook">
      <div class="pb-h"><h3>我的审查口径</h3>
        <div class="sp"></div>
        <span class="muted" style="font-size:12px">关掉的项不再报出；自定义规则按关键词命中</span></div>
      <div class="pb-b">
        <div class="pb-left">
          <div class="pb-t">自定义规则 <span class="tag tag-neutral">${(pb.custom||[]).length}</span></div>
          ${(pb.custom||[]).map(c=>`<div class="pb-row">
            <b>${esc(c.title)}</b>
            <span class="pb-kw">${esc(c.keywords)}</span>
            <span class="muted" style="font-size:12px">${esc(layers.find(L=>L.id===c.layer)?.name||c.layer)} · ${esc(SEV[c.severity]||c.severity)}</span>
            <div class="sp"></div>
            <button class="btn-mini" data-del="${esc(c.id)}">删除</button></div>`).join('') || '<p class="muted" style="font-size:12.5px;margin:6px 0 0">还没有自定义规则。比如加一条“必须写明数据存储地”，关键词填“存储地,数据中心”。</p>'}
          <form class="pb-form" id="pb-form">
            <input name="title" placeholder="规则名，例如：必须写明数据存储地" required>
            <input name="keywords" placeholder="关键词，逗号分隔，例如：存储地,数据中心" required>
            <div class="pb-line">
              <select name="layer">${layers.map(L=>`<option value="${L.id}">${esc(L.name)}</option>`).join('')}</select>
              <select name="severity"><option value="high">高</option><option value="medium" selected>中</option><option value="low">低</option></select>
              <button class="btn btn-primary btn-sm" type="submit">添加</button>
            </div>
          </form>
        </div>
      </div>
    </div>
    <p class="muted" style="font-size:12px;margin-top:16px">「典型原文」为按常见 SaaS 条款改写的示意写法，不是任何厂商的真实原文，不能作为证据引用。</p>`;

  const saveOff = async () => {
    const disabled = [...document.querySelectorAll('.rsw input')].filter(i=>!i.checked).map(i=>i.dataset.rid);
    await fetch('api/rules/settings', {method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({disabled})});
    toast(disabled.length ? `已关掉 ${disabled.length} 条，下次审查生效` : '已恢复默认口径');
  };
  document.querySelectorAll('.rsw input').forEach(i => i.addEventListener('click', e => e.stopPropagation()));
  document.querySelectorAll('.rsw input').forEach(i => i.addEventListener('change', saveOff));
  document.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', async e => {
    e.preventDefault();
    await fetch('api/custom-rules/' + b.dataset.del, {method:'DELETE'});
    delete state.rules; delete state.playbook; renderRules();
  }));
  const form = $('#pb-form');
  if (form) form.addEventListener('submit', async e => {
    e.preventDefault();
    const fd = new FormData(form);
    const r = await fetch('api/custom-rules', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({title: fd.get('title'), keywords: fd.get('keywords'), layer: fd.get('layer'), severity: fd.get('severity')})});
    if (!r.ok) { toast((await r.json()).detail || '添加失败'); return; }
    delete state.rules; delete state.playbook; renderRules();
  });

  const box = $('#rq');
  if (state.ruleFocus) {
    const fid = state.ruleFocus; state.ruleFocus = null;
    box.value = fid; box.dispatchEvent(new Event('input'));
    const card = [...document.querySelectorAll('.rcard')].find(el => el.querySelector('.rid')?.textContent.trim() === fid);
    if (card) { card.open = true; setTimeout(() => card.scrollIntoView({ behavior: 'smooth', block: 'center' }), 60); }
  }
  box.addEventListener('input', () => {
    const q = box.value.trim().toLowerCase();
    document.querySelectorAll('.rcard').forEach(el => {
      const hit = !q || el.textContent.toLowerCase().includes(q);
      el.style.display = hit ? '' : 'none';
    });
    document.querySelectorAll('.rband').forEach(b => {
      const any = [...b.querySelectorAll('.rcard')].some(el => el.style.display !== 'none');
      b.style.display = any ? '' : 'none';
    });
  });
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
  const card = (name, m, cls) => `<div class="stat"><div class="k">${name}</div>
    <div class="v ${cls||''}">${(m.f1*100).toFixed(1)}<span style="font-size:14px">%</span></div>
    <div class="d">P ${(m.precision*100).toFixed(1)}% · R ${(m.recall*100).toFixed(1)}% · F1</div></div>`;
  const rows = (ev.records || []).map(rec => `<tr>
    <td>${esc(rec.contract_id || rec.doc || rec.name || '—')}</td>
    <td>${(rec.ground_truth || rec.gold || []).length}</td>
    <td>${(rec.before?.tp || []).length}</td>
    <td>${(rec.before?.fn || []).length} → ${(rec.after?.fn || []).length}</td>
    <td>${(rec.after?.fp || []).length}</td>
  </tr>`).join('');

  $('#view').innerHTML = `
    <h1 class="view-h1">评测与 Badcase</h1>
    <p class="view-sub">金标集：${(ev.records||[]).length} 份逐条标注合同、${(ev.records||[]).reduce((a,r)=>a+((r.ground_truth||r.gold||[]).length),0)} 条规则级标准答案。样本量小，呈现的是趋势而不是"准确率 99%"。</p>
    <div class="stat-grid">
      ${card('关键词层 F1', k, 'v-dim')}
      ${card('精修后 F1', l, '')}
      <div class="stat"><div class="k">漏报变化</div><div class="v">${k.fn} → ${l.fn}</div><div class="d">条</div></div>
      <div class="stat"><div class="k">误报变化</div><div class="v">${k.fp} → ${l.fp}</div><div class="d">条</div></div>
    </div>

    <div class="panel"><div class="panel-h"><h3>逐份结果</h3></div>
      <table class="table"><thead><tr><th>合同</th><th>金标</th><th>命中</th><th>漏报 前→后</th><th>误报（精修后）</th></tr></thead>
      <tbody>${rows}</tbody></table></div>

    <div class="panel"><div class="panel-h"><h3>Badcase 记录</h3><div class="sp"></div>
      <span class="muted" style="font-size:12px">用户在报告页标注的错例</span></div>
      ${bc.badcases.length ? `<table class="table"><thead><tr><th>合同</th><th>条款</th><th>类型</th><th>备注</th><th>时间</th></tr></thead>
        <tbody>${bc.badcases.map(b => `<tr><td>${esc(b.title || '—')}</td><td class="mono">${esc(b.rule_id)}</td>
          <td>${b.kind === 'miss' ? '漏报' : '误报'}</td><td class="muted">${esc(b.note)}</td><td class="muted">${fmtTime(b.created_at)}</td></tr>`).join('')}</tbody></table>`
        : '<div class="empty" style="padding:32px">还没有 Badcase 记录。在报告页把错误命中的条款标为误报即可。</div>'}
    </div>

    <div class="panel"><div class="panel-h"><h3>这组数字的口径</h3></div>
      <div class="panel-b" style="display:grid;grid-template-columns:1fr 1fr;gap:18px 28px;font-size:12.8px;line-height:1.85;color:var(--ink-2)">
        <div><b>金标来源</b><br>2 份合同、13 条规则级人工标注（R## 口径）。样本小，只能看趋势，不代表泛化水平。</div>
        <div><b>关键词层 vs 精修层</b><br>关键词层是规则初筛的召回上限；精修层让模型逐条复核并补漏，代价是少量误报与延迟。</div>
        <div><b>误报</b><br>命中了但原文并非该风险条款。精修层靠“先引用原文再判断”把误报压到近零，但补漏会引入新误报。</div>
        <div><b>不可外推</b><br>本产品只做采购方视角的条款初筛，不替代律师意见；没有真实用户验证与付费验证。</div>
      </div></div>`;
}

/* ------------------------------------------------ 设置 */
async function renderSettings() {
  $('#page-title').textContent = '设置';
  const u = state.me;
  const p = state.prefs;

  $('#view').innerHTML = `
    <h1 class="view-h1">设置</h1>
    <p class="view-sub">这里改的东西会直接影响审查流程与台账提醒，不是摆设。</p>

    <div class="panel" style="margin-bottom:14px">
      <div class="panel-h"><h3>数据怎么走</h3><div class="sp"></div>
        <span class="tag tag-neutral">关键词档：不出网 · 精修档：只出发命中片段</span></div>
      <div style="padding:4px 18px 16px;font-size:13px;line-height:1.9;color:var(--ink-2)">
        <div>· <b>关键词档</b>：完全本地。合同文本只进本机 SQLite，不调用任何外部接口。</div>
        <div>· <b>LLM 精修档</b>：只把<b>命中的条款候选片段（每条最多约 700 字，通常 200–400 字）</b>发给模型做“这条是不是误报”的判断，
          不发全文、不发合同以外的文件；模型返回的是“保留/删除”的布尔判断，不生成新条款。
          <b>注意：片段里可能带公司名、联系人、金额，当前没有自动脱敏</b>，粘贴合同前请自行删掉敏感信息；不接受任何文本出网就用关键词档。</div>
        <div>· <b>数据控制权</b>：我方不做训练、不自行留存；接口方是否留存/用于训练以其政策为准，我们未做独立审计（不写“保证不留存”）。审查报告、原文、处置记录都存在贵司自有的库里，
          导出与删除都在本页完成。</div>
        <div>· <b>如果你不接受任何文本出网</b>：只用关键词档，把精修关掉即可，产品照样可用（会多报一些误报，需要人工扫一眼）。</div>
      </div>
    </div>

    <div class="set-grid">
      <div class="panel">
        <div class="panel-h"><h3>账号</h3><div class="sp"></div>
          <span class="muted" style="font-size:12px">${esc(u.email)}</span></div>
        <div class="panel-b">
          <label class="fld"><span>名字</span><input id="st-name" value="${esc(u.name || '')}"></label>
          <label class="fld"><span>公司</span><input id="st-comp" value="${esc(u.company || '')}" placeholder="例：示例科技有限公司"></label>
          <label class="fld"><span>角色</span><input id="st-role" value="${esc(u.role || '')}" placeholder="例：采购负责人 / 行政 / 财务"></label>
          <div class="fld-row"><button class="btn btn-primary" id="st-save">保存资料</button>
            <span class="muted" id="st-msg" style="font-size:12.5px"></span></div>
          <p class="muted" style="font-size:12px;margin:8px 0 0">角色会写进报告页脚，面试演示时对方能一眼看出“谁在用这个产品”。</p>
        </div>
      </div>

      <div class="panel">
        <div class="panel-h"><h3>审查偏好</h3></div>
        <div class="panel-b">
          <div class="fld"><span>默认档位</span>
            <div class="seg" id="st-mode">
              <button data-mode="fast" class="${p.default_mode === 'fast' ? 'on' : ''}">快速（纯规则，约 0.1s）</button>
              <button data-mode="refine" class="${p.default_mode === 'refine' ? 'on' : ''}">精修（调模型，约 20s）</button>
            </div>
          </div>
          <label class="fld"><span>到期提醒提前</span>
            <select id="st-days">
              ${[30, 60, 90].map(d => `<option value="${d}" ${p.remind_days === d ? 'selected' : ''}>${d} 天</option>`).join('')}
            </select>
          </label>
          <div class="fld-row"><button class="btn btn-primary" id="st-save2">保存偏好</button>
            <span class="muted" id="st-msg2" style="font-size:12.5px"></span></div>
          <p class="muted" style="font-size:12px;margin:8px 0 0">换档位只改“下次新建审查”的默认值；已生成的报告不会被改动。提醒天数会同时作用于工作台和台账的临期列表。</p>
        </div>
      </div>

      <div class="panel">
        <div class="panel-h"><h3>审查引擎</h3><div class="sp"></div>
          <span class="tag ${state.llm ? 'tag-low' : 'tag-neutral'}">${state.llm ? '模型已连接' : '仅关键词模式'}</span></div>
        <div class="panel-b" style="font-size:13.5px">
          <div class="kv"><span>模型</span><b>${esc(state.model || '未配置')}</b></div>
          <div class="kv"><span>规则</span><b>18 条 / 4 层</b></div>
          <div class="kv"><span>模型能力边界</span><b>只做保留/删除、给理由、定位原文</b></div>
          <p class="muted" style="font-size:12px;margin:10px 0 0">没有模型时产品仍可用：关键词规则 + 人工复核是保底路径，不会因为 Key 失效就出不了报告。</p>
        </div>
      </div>

      <div class="panel">
        <div class="panel-h"><h3>数据怎么走</h3><div class="sp"></div>
          <span class="tag tag-neutral">准入说明</span></div>
        <div class="panel-b" style="font-size:13.5px">
          <div class="kv"><span>关键词档</span><b>不出网，规则跑在服务进程里</b></div>
          <div class="kv"><span>模型精修</span><b>只发命中的条款片段，不发整份合同</b></div>
          <div class="kv"><span>片段里有什么</span><b>可能含公司名、联系人、金额；未自动脱敏</b></div>
          <div class="kv"><span>存在哪</span><b>本部署机的 SQLite，删记录即删行</b></div>
          <p class="muted" style="font-size:12px;margin:10px 0 0">
            做不到的先说：目前没有私有化一体包，也没有可配置的保留期；不要上传含身份证号、银行卡号的合同。
            这份说明是产品边界，不是合规认证。
          </p>
        </div>
      </div>

      <div class="panel">
        <div class="panel-h"><h3>数据</h3><div class="sp"></div>
          <span class="muted" style="font-size:12px">共 ${(state.stats && state.stats.reviews) || 0} 份审查记录</span></div>
        <div class="panel-b">
          <div class="fld-row" style="margin-bottom:12px">
            <a class="btn" href="api/export?format=csv" download>导出 CSV</a>
            <a class="btn" href="api/export?format=json" download>导出 JSON</a>
          </div>
          <p class="muted" style="font-size:12px;margin:0 0 14px">CSV 带 UTF-8 BOM，Excel 直接打开不乱码；导出的是一份合同一行，含结论、风险分、命中数、已采纳/已忽略。</p>
          <div class="danger">
            <b>清空全部审查记录</b>
            <p class="muted" style="font-size:12px;margin:4px 0 8px">会删除合同、条款、分享链接；不可恢复。输入 <span class="mono">DELETE</span> 后按钮才可点。</p>
            <div class="fld-row">
              <input id="st-confirm" placeholder="输入 DELETE" style="width:150px">
              <button class="btn btn-danger" id="st-purge" disabled>清空</button>
              <span class="muted" id="st-msg3" style="font-size:12.5px"></span>
            </div>
          </div>
        </div>
      </div>

      <div class="panel">
        <div class="panel-h"><h3>会话</h3></div>
        <div class="panel-b">
          <button class="btn" id="logout2">退出登录</button>
        </div>
      </div>
    </div>`;

  $('#logout2').onclick = logout;

  $('#st-save').onclick = async () => {
    const msg = $('#st-msg');
    msg.textContent = '保存中…';
    try {
      const r = await api('api/me', { method: 'PATCH', body: JSON.stringify({
        name: $('#st-name').value, company: $('#st-comp').value, role: $('#st-role').value }) });
      state.me = r.user;
      $('#uname').textContent = r.user.name;
      $('#ucomp').textContent = r.user.company || r.user.email;
      $('#avatar').textContent = (r.user.name || '?').slice(0, 1);
      msg.textContent = '已保存';
    } catch (e) { msg.textContent = e.message; }
  };

  let mode = p.default_mode;
  $$('#st-mode button').forEach(b => b.onclick = () => {
    mode = b.dataset.mode;
    $$('#st-mode button').forEach(x => x.classList.toggle('on', x === b));
  });
  $('#st-save2').onclick = async () => {
    const msg = $('#st-msg2');
    msg.textContent = '保存中…';
    try {
      state.prefs = await api('api/prefs', { method: 'PUT', body: JSON.stringify({
        default_mode: mode, remind_days: Number($('#st-days').value) }) });
      msg.textContent = '已保存，下次新建审查生效';
    } catch (e) { msg.textContent = e.message; }
  };

  const cf = $('#st-confirm'), btn = $('#st-purge');
  cf.addEventListener('input', () => { btn.disabled = cf.value.trim() !== 'DELETE'; });
  btn.onclick = async () => {
    const msg = $('#st-msg3');
    btn.disabled = true; msg.textContent = '删除中…';
    try {
      const r = await api('api/data/purge', { method: 'POST' });
      msg.textContent = `已删除 ${r.deleted} 份记录`;
      state.reviews = []; state.stats = { reviews: 0, hits: 0, high: 0, avg_score: 0 };
      cf.value = '';
    } catch (e) { msg.textContent = e.message; btn.disabled = false; }
  };
}

/* ------------------------------------------------ 启动 */
async function logout() {
  await api('api/auth/logout', { method: 'POST' }).catch(() => {});
  location.href = 'login';
}

async function boot() {
  const sm = location.pathname.match(/^\/share\/([A-Za-z0-9_-]+)$/);
  if (sm) {
    document.body.classList.add('share-mode');
    $('#llm-tag').style.display = 'none';
    $('#btn-logout').style.display = 'none';
    try {
      await renderReview(null, sm[1]);
    } catch (e) {
      $('#view').innerHTML = `<div class="empty"><div class="big">!</div>${esc(e.message)}</div>`;
    }
    return;
  }
  try {
    const me = await api('api/me');
    state.me = me.user; state.llm = me.llm; state.model = me.model;
    state.samples = (await api('api/samples')).samples;
    state.prefs = await api('api/prefs').catch(() => state.prefs);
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
/* 放回被模型删掉的条款：调 /restore 后整页重绘，让用户看到条数变了 */
document.addEventListener('click', async (e) => {
  const btn = e.target.closest('[data-restore]');
  if (!btn) return;
  const rid = (location.hash || '').split('/')[2];
  if (!rid) return;
  btn.disabled = true; btn.textContent = '放回中…';
  try {
    const r = await api(`api/reviews/${rid}/restore`, { method: 'POST', body: JSON.stringify({ rule_id: btn.dataset.restore }) });
    toast(`已放回 ${btn.dataset.restore}，现在保留 ${r.report.findings.length} 条`);
    renderReview(rid);
  } catch (err) {
    toast(err.message);
    btn.disabled = false; btn.textContent = '放回报告';
  }
});

/* ------------------------------------------------ 合同台账 */
const fmtMoney = n => (n == null || n === '') ? '—'
  : (Math.abs(n) >= 10000 ? `${(n / 10000).toFixed(Number.isInteger(n / 10000) ? 0 : 1)} 万` : String(n));
const ledgerFilter = { v: 'all' };

// 续约建议：只解释“为什么这么建议”，不假装懂供应商报价
function rnCell(r) {
  const rn = r.renewal;
  if (!rn) return '<span class="muted">—</span>';
  return `<div class="rn rn-${rn.tone}">
      <b>${esc(rn.label)}</b>
      <div class="muted" style="font-size:11.5px;line-height:1.45;margin-top:2px">${esc(rn.reasons[0] || '')}</div>
    </div>`;
}

async function renderLedger() {
  $('#page-title').textContent = '合同台账';
  const led = await api(`api/ledger?horizon=${state.prefs.remind_days}`);
  const s = led.stats || {};
  const rows = led.rows || [];
  const horizon = led.horizon || 90;

  const dueCell = r => {
    if (r.days_left == null) return `<span class="muted" style="font-size:12.5px">未设</span>`;
    const t = r.days_left < 0 ? `<b style="color:var(--high)">已过期 ${-r.days_left} 天</b>`
      : r.days_left === 0 ? `<b style="color:var(--high)">今天到期</b>`
      : r.days_left <= 30 ? `<b style="color:#B7791F">还有 ${r.days_left} 天</b>`
      : `<span class="muted">还有 ${r.days_left} 天</span>`;
    return `<div>${t}</div><div class="muted" style="font-size:12px">${esc(r.due_date || '')}</div>`;
  };

  const filtered = {
    all: rows,
    expiring: rows.filter(r => r.days_left != null && r.days_left >= 0 && r.days_left <= horizon),
    overdue: rows.filter(r => r.days_left != null && r.days_left < 0),
    no_due: rows.filter(r => r.days_left == null),
  }[ledgerFilter.v] || rows;

  const chips = [['all', `全部 ${rows.length}`], ['expiring', `临期 ${s.expiring || 0}`],
    ['overdue', `已过期 ${s.overdue || 0}`], ['no_due', `未设到期日 ${s.no_due || 0}`]]
    .map(([k, label]) => `<button class="chip${ledgerFilter.v === k ? ' on' : ''}" data-lf="${k}">${label}</button>`).join('');

  $('#view').innerHTML = `
    <div style="display:flex;align-items:flex-end;gap:16px;margin-bottom:22px">
      <div>
        <h1 style="font-size:26px">合同台账</h1>
        <div class="muted" style="font-size:13px;margin-top:6px">按到期日排的合同清单。它只做提醒，不会自动续约、也不会替你改合同。</div>
      </div>
      <div style="flex:1"></div>
      <a class="btn btn-primary" href="#/new">＋ 审新合同</a>
    </div>

    <div class="stat-grid">
      <div class="stat"><div class="k">在管合同</div><div class="v">${s.contracts || 0}</div><div class="d">份</div></div>
      <div class="stat"><div class="k">在途金额</div><div class="v">${fmtMoney(s.amount_total)}</div><div class="d">已填金额合计</div></div>
      <div class="stat"><div class="k">${horizon} 天内到期</div><div class="v">${s.expiring || 0}</div><div class="d">该谈续约了</div></div>
      <div class="stat"><div class="k">已过期</div><div class="v" style="color:var(--high)">${s.overdue || 0}</div><div class="d">可能已自动续约</div></div>
    </div>

    <div class="panel">
      <div class="panel-h"><h3>合同清单</h3><div class="sp"></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">${chips}</div></div>
      ${rows.length ? `<table class="table"><thead><tr>
        <th>合同</th><th>金额</th><th>到期</th><th>续约建议</th><th>风险</th><th>签署状态</th><th>审查结论</th>
      </tr></thead><tbody>
        ${filtered.map(r => {
          const v = VERDICT[r.verdict] || { label: '—', cls: 'tag-neutral' };
          const st = RSTATUS[r.status] || RSTATUS.open;
          return `<tr data-id="${r.id}" style="cursor:pointer">
            <td><div style="font-weight:500">${esc(r.title)}</div>
                <div class="muted" style="font-size:12px">${esc(r.vendor || '—')} · ${esc(r.doc_type || '')}</div></td>
            <td>${fmtMoney(r.amount)}</td>
            <td>${dueCell(r)}</td>
            <td>${rnCell(r)}</td>
            <td><b>${r.risk_score}</b><span class="muted"> / 100</span><div class="muted" style="font-size:12px">高 ${r.high || 0} · 中 ${r.mid || 0}</div></td>
            <td><span class="tag ${st.cls}">${st.label}</span></td>
            <td><span class="tag ${v.cls}">${v.label}</span></td>
          </tr>`;
        }).join('')}
      </tbody></table>`
      : `<div class="empty"><div class="big">◷</div>还没有合同。<a href="#/new" style="color:var(--accent)">先审一份 →</a></div>`}
      <div class="panel-b"><p class="muted" style="font-size:12.5px">金额由你在报告页手填，单位自行统一（建议都按万元）；不同币种请勿直接相加。到期日建议填"当前周期结束日"，不是首次签约日。</p></div>
    </div>`;

  $$('[data-lf]').forEach(b => b.onclick = () => { ledgerFilter.v = b.dataset.lf; renderLedger(); });
  $$('#view tbody tr[data-id]').forEach(tr => tr.onclick = () => { location.hash = `#/review/${tr.dataset.id}`; });
}

boot();


/* ------------------------------------------------ 定价（对外页） */
async function renderPricing() {
  $('#page-title').textContent = '定价';
  const tiers = [
    { name: '试用', price: '¥0', unit: '3 份 / 月', feats: ['关键词规则档（全 18 条）', '条款引用 + 谈判话术', '合同台账与到期提醒', '无 LLM 精修'], cta: '直接开始', hot: false },
    { name: '专业版', price: '¥399', unit: '/ 月 · 年付 ¥3,990', feats: ['不限份数关键词审查', 'LLM 精修（每日 200 次全站额度）', '自定义口径（关闭细项 / 加自己的规则）', 'Word 报告导出 / 只读分享链接', '采购方立场 + 市场基准'], cta: '联系购买', hot: true },
    { name: '团队版', price: '¥1,299', unit: '/ 月 · 3 席位起', feats: ['专业版全部', '共享审查口径（团队 Playbook）', '多席位与审批回传', '私有化 / 专属部署（另议）'], cta: '预约演示', hot: false },
  ];
  $('#view').innerHTML = `
    <h1 class="view-h1">定价</h1>
    <p class="view-sub">按「审一份合同的工时」计价：外部律师初审一份 SaaS 主协议按假设为 2–4 小时、800–1,500 元/小时<b>（假设口径，未经实测）</b>，这里的目标是把这段工时压到 10 分钟以内、且留下可复核的依据。</p>
    <div class="tiers">${tiers.map(t => `
      <div class="tier ${t.hot ? 'hot' : ''}">
        ${t.hot ? '<div class="tier-badge">最常选</div>' : ''}
        <div class="tier-name">${esc(t.name)}</div>
        <div class="tier-price">${esc(t.price)}<span>${esc(t.unit)}</span></div>
        <ul class="tier-feats">${t.feats.map(f => `<li>${esc(f)}</li>`).join('')}</ul>
        <button class="btn ${t.hot ? 'btn-primary' : ''} btn-block" data-tier="${esc(t.name)}">${esc(t.cta)}</button>
      </div>`).join('')}
    </div>
    <div class="pricing-note">
      <div><b>怎么算这笔账</b>：一个采购/行政每季度签 6–10 份 SaaS，人工通读一份多久<b>尚未实测</b>（受访者自述从 40 分钟到 2–3 小时不等），且容易漏「自动续约 / 单方涨价 / 数据训练」三类条款；
        用工具把「找条款」压到分钟级，省下的是重复劳动，不是律师的判断。</div>
      <div><b>定价依据</b>：竞品法天使合同审查档 ¥1,999 起、幂律 MeCheck 面向法务团队；
        本产品不打法务团队，打「没有专职法务、但每季度要签几份 SaaS」的采购/行政，所以按「月费 + 份数」而不是「按份收费」。</div>
      <div><b>谁买单</b>：只做<b>公司采购</b>，不设个人版。理由是访谈里 4 人有 2 人明确"不可能自费"（数据合规、出了事谁负责），
        另 2 人虽说自己能掏钱，但同样说"真用起来还是要走公司流程"。所以定价按「公司月费 + 席位」，签合同、开发票、走对公。</div>
      <div><b>还没验证的</b>：以上是假设，不是实测——没有付费用户、没有定价测试、没有转化数据。真上线前要先做 10 次价格访谈。</div>
    </div>
    <p class="muted" style="font-size:12px;margin-top:14px">P.S. 当前为演示环境，所有套餐都可直接体验全部功能，不涉及支付。</p>`;
  $$('[data-tier]').forEach(b => b.onclick = () => toast(`已记录意向：${b.dataset.tier}（演示环境，不会真的下单）`));
}
