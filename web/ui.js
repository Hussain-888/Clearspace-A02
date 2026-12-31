const get = id => document.getElementById(id);
let plan;
const selected = new Set();
let tab = 'review';

function message(text, error = false) {
  get('notice').textContent = text;
  get('notice').className = error ? 'error' : '';
}

async function request(action, data = {}) {
  const response = await fetch('/' + action, {
    method: 'POST',
    headers: {'X-Session': '__TOKEN__', 'Content-Type': 'application/json'},
    body: JSON.stringify(data)
  });
  const value = await response.json();
  if (!response.ok) throw new Error(value);
  return value;
}

const make = (type, text, css) => {
  const el = document.createElement(type);
  if (text != null) el.textContent = text;
  if (css) el.className = css;
  return el;
};
function size(value) {
  let unit = 0;
  while (Math.abs(value) >= 1024 && unit < 4) { value /= 1024; unit++; }
  return value.toLocaleString(undefined, {maximumFractionDigits:2}) + ' ' + ['B','KiB','MiB','GiB','TiB'][unit];
}
const panel = get('panel');
const dialog = document.querySelector('dialog');
let pending, comparison, busy = false;
function table(headers, rows) {
  const area = make('div', null, 'scroll');
  const t = make('table'), header = make('tr');
  headers.forEach(h => header.append(make('th',h)));
  t.append(header);
  for (const cells of rows) {
    const tr = make('tr');
    for (const content of cells) {
      const td = make('td');
      td.append(content);
      tr.append(td);
    }
    t.append(tr);
  }
  area.append(t);
  panel.append(area);
}
function actionButton(action, row) {
  const title = {move:'Quarantine', restore:'Restore', purge:'Delete permanently'}[action];
  const b = make('button',title,action==='purge'?'danger':'');
  b.onclick = () => {
    pending = {action, id:row.id, session:plan.session};
    get('title').textContent = title + '?';
    const info = action==='move' ? row.reason + '\nMove to ' + plan.vault :
      action==='restore' ? 'Return the held item to its original location. Existing items are protected.' :
      'This permanently deletes the held copy and cannot be undone.\nType DELETE ' + row.path;
    get('detail').textContent = plan.folder + '\n' + row.path + '  ·  ' + size(row.size) + '\n\n' + info;
    get('warning').hidden = action !== 'purge';
    get('phrase').value = '';
    get('approve').textContent = title;
    get('approve').className = action==='purge'?'danger':'primary';
    dialog.showModal();
  };
  return b;
}
function cleanupPanel() {
  const candidates = plan.rows.filter(row => row.eligible);
  panel.append(make('h2','Cleanup plan'), make('p', plan.folder, 'path'));
  if (!candidates.length) {
    panel.append(make('p','No eligible items. Review the scan for reasons.'));
    return;
  }
  panel.append(make('p','Choose recommended items to quarantine. You can restore them individually from history.'));
  const bar = make('div',null,'planbar');
  const summary = make('div',null,'wide');
  const count = make('strong');
  const review = make('button','Review selection','primary');
  const toggle = make('button');
  summary.append(count,make('small','Same-drive move · 0 B freed immediately'));
  bar.append(summary,toggle,review);
  panel.append(bar);
  const boxes = [];
  const selection = () => candidates.filter(r => selected.has(r.id));
  const total = rows => size(rows.reduce((sum,r) => sum + r.size,0));
  function update() {
    const rows = selection();
    count.textContent = rows.length + ' of ' + candidates.length + ' selected · ' + total(rows);
    review.disabled = !rows.length;
    toggle.textContent = rows.length ? 'Clear selection' :
      candidates.length > plan.plan_limit ? 'Select first ' + plan.plan_limit : 'Select all';
    for (const box of boxes) {
      box.checked = selected.has(box.value);
      box.disabled = !box.checked && rows.length >= plan.plan_limit;
      box.closest('tr').classList.toggle('chosen',box.checked);
    }
  }
  toggle.onclick = () => {
    if (selected.size) selected.clear();
    else candidates.slice(0,plan.plan_limit).forEach(r => selected.add(r.id));
    update();
  };
  review.onclick = () => {
    const rows = selection();
    pending = {action:'batch', ids:rows.map(r=>r.id), session:plan.session};
    get('title').textContent = 'Quarantine ' + rows.length + (rows.length===1?' item?':' items?');
    const paths = rows.map(r => r.path + '  ·  ' + size(r.size)).join('\n');
    get('detail').textContent = [plan.folder,paths,'Total: '+total(rows)+' · 0 B freed immediately',
      'Move to '+plan.vault,'If a move fails, earlier moves remain in history for restoration.'].join('\n\n');
    get('warning').hidden = true;
    get('phrase').value = '';
    get('approve').textContent = 'Approve quarantine';
    get('approve').className = 'primary';
    dialog.showModal();
  };
  if (candidates.length > plan.plan_limit) panel.append(make('p','Choose up to '+plan.plan_limit+' items per plan.'));
  table(['Include in plan','Size','Why it qualifies','Utility / 100'],candidates.map(r => {
    const label = make('label',null,'pick');
    const box = make('input');
    box.type = 'checkbox';
    box.value = r.id;
    boxes.push(box);
    box.onchange = () => {
      if (box.checked) selected.add(r.id);
      else selected.delete(r.id);
      update();
    };
    label.append(box,make('span',r.path,'path'));
    return [label,size(r.size),r.reason,make('strong',r.score)];
  }));
  update();
}

function show(name) {
  tab = name;
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.id===tab));
  panel.replaceChildren();
  const summary = get('summary');
  summary.replaceChildren();
  if (plan && tab!=='compare') {
    for (const [label,value] of [['Files measured',plan.files],['Inspected size',size(plan.size)],
         ['Eligible to move',size(plan.potential)],['In quarantine',size(plan.held)]]) {
      const card = make('div');
      card.append(make('small',label),make('strong',value));
      summary.append(card);
    }
  }
  if (tab==='compare') {
    panel.append(make('h2','Controlled benchmark'),make('p','A separate test workspace with known labels. Each grouped folder counts as one decision.'));
    if (comparison) {
      panel.append(make('p',comparison[0].files+' seeded files · '+comparison[0].total+' decisions'));
      table(['Method','Correct','Accuracy','Recommended','Unsafe','Unsafe suggestions blocked'],
        comparison.map(r=>[r.method,r.correct+'/'+r.total,r.accuracy+'%',r.recommended,r.unsafe,r.blocked]));
    }
    return;
  }
  if (!plan) {
    panel.append(make('h2','Ready to scan'),make('p','Choose a folder above to see recommendations and its quarantine history.'));
    return;
  }
  if (tab==='cleanup') return cleanupPanel();
  if (tab==='history') {
    panel.append(make('h2','Quarantine history'),make('p','Workspace: '+plan.folder),
      make('p','Vault: '+plan.vault+' — each stored name is shown below.'));
    if (!plan.history.length) return panel.append(make('p','No items moved for this workspace.'));
    table(['Original path','Size','Moved (UTC)','Status','Actions'],plan.history.map(r=>{
      const buttons = make('div',null,'actions');
      const path = make('div',r.path);
      if (r.state==='held') {
        path.append(make('small',r.id));
        buttons.append(actionButton('restore',r),actionButton('purge',r));
      }
      return [path,size(r.size),r.created,make('span',r.state,'tag '+r.state),buttons];
    }));
    return;
  }
  const count = status=>plan.rows.filter(r=>r.status===status).length;
  panel.append(make('h2',count('recommend')+' recommended · '+count('review')+' for review · '+count('protected')+' protected'));
  const controls = make('div',null,'fields filters');
  const search = make('input'), filter = make('select');
  search.placeholder = 'Filter by path';
  search.setAttribute('aria-label','Filter by path');
  filter.setAttribute('aria-label','Decision');
  for (const [v,label] of [['','All decisions'],['recommend','Recommended'],['review','Needs review'],['protected','Protected']]) filter.add(new Option(label,v));
  controls.append(search,filter);
  if (count('recommend')) {
    const openPlan = make('button','Build cleanup plan','primary');
    openPlan.onclick = () => show('cleanup');
    controls.append(openPlan);
  }
  panel.append(controls);
  let offset = 0;
  function draw() {
    while (controls.nextSibling) controls.nextSibling.remove();
    const rows = plan.rows.filter(r=>(!filter.value || r.status===filter.value) && r.path.toLowerCase().includes(search.value.toLowerCase()));
    if (!rows.length) return panel.append(make('p','No matching items.'));
    table(['Relative path','Size','Evidence','Utility / 100','Action'], rows.slice(offset,offset+50).map(r=>{
      const score = make('div',r.score ?? '—');
      if (r.formula) score.append(make('small',r.formula));
      return [make('div',r.path,'path'),size(r.size),r.reason,score,r.eligible?actionButton('move',r):make('span',r.status,'tag '+r.status)];
    }));
    if (rows.length>50) {
      const pages = make('div',null,'actions');
      for (const [step,title] of [[-50,'Previous'],[50,'Next']]) {
        const button = make('button',title);
        button.disabled = offset+step<0 || offset+step>=rows.length;
        button.onclick = ()=>{offset+=step;draw();controls.scrollIntoView();};
        pages.append(button);
      }
      pages.append(make('small',(offset+1)+' – '+Math.min(offset+50,rows.length)+' of '+rows.length));
      panel.append(pages);
    }
  }
  search.oninput = filter.onchange = ()=>{offset=0;draw();};
  draw();
}
async function run(action, data={}) {
  if (busy) return;
  busy=true;
  document.querySelector('main').inert=true;
  message(action==='browse'?'Choose a local folder…':'Working locally…');
  try {
    const result = await request(action,data);
    if (action==='example' || action==='browse') {
      if (!result) return message('Selection cancelled.');
      get('folder').value=result;
      reset();
      return message('Folder selected. Click Scan folder to preview.');
    }
    if (action==='compare') {
      comparison=result;
      show('compare');
      return message('Benchmark complete. Your project was untouched.');
    }
    selected.clear();
    plan=result;
    get('folder').value=plan.folder;
    show(action==='scan'?'review':'history');
    if (action!=='scan') get('notice').scrollIntoView({block:'center'});
    if (action==='batch') {
      const result = plan.batch;
      let text = 'Quarantined '+result.moved.length+' of '+result.total+' items. ';
      text += result.stopped ? 'Stopped at '+result.stopped+'. '+result.error+' Check history.' :
        'Use Restore to return an item to its original folder.';
      return message(text,Boolean(result.stopped));
    }
    message({scan:'Scan complete in '+plan.elapsed+' s. Review the evidence before moving items.',
      move:'Moved to quarantine. Restore from the history below.',restore:'Restored to the original path.',
      purge:'Deleted permanently. Observed free space change including other disk activity: '+size(plan.free_delta ?? 0)}[action]);
  } catch(e) {
    if (!['compare','example','browse'].includes(action)) {
      selected.clear();
      plan = null;
      show('review');
    }
    message(e.message+' Rescan and check history before retrying.', true);
  } finally {
    busy=false;
    document.querySelector('main').inert=false;
  }
}
function reset() {
  selected.clear();
  plan=null;
  get('inactive').checked=false;
  show('review');
  message('Scan this folder for a fresh preview.');
}
get('cancel').onclick=()=>dialog.close();
get('confirm').onsubmit=e=>{
  e.preventDefault();
  dialog.close();
  run(pending.action,{...pending,approved:true,phrase:get('phrase').value});
};
get('folder').oninput=reset;
get('browse').onclick=()=>run('browse');
get('sample').onclick=()=>run('example');
get('scan').onclick=()=>run('scan',{folder:get('folder').value,priority:get('priority').value,inactive:get('inactive').checked});
get('inactive').onchange=get('priority').onchange=()=>{if(plan)get('scan').click();};
get('review').onclick=()=>show('review');
get('cleanup').onclick=()=>show('cleanup');
get('history').onclick=()=>show('history');
get('compare').onclick=()=>run('compare');
show('review');
