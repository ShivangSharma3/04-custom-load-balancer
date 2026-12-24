const el = id => document.getElementById(id);
const hints = {
  'round-robin':'Take turns across all ready servers.',
  weighted:'Send six requests per cycle with a 3 : 2 : 1 split across A, B and C.',
  'least-connections':'Choose the server with the fewest requests in flight.',
  'ip-hash':'Keep one client IP on the same server while the pool is stable.'
};
const paths = document.querySelectorAll('path');
let updating = false;
async function put(path, body) {
  const response = await fetch(path, {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  if (!response.ok) throw Error('Control update failed.');
}
async function change(path, body) {
  updating = true;
  try { await put(path, body); }
  catch (error) { el('result').textContent = error.message; }
  finally { updating = false; refresh(); }
}
function drawNode(node) {
  let card = el('node' + node.id);
  if (!card) {
    card = document.createElement('div');
    card.id = 'node' + node.id;
    card.innerHTML = '<div><b></b><small></small></div><button></button>';
    el('nodes').append(card);
  }
  const ready = node.enabled && node.healthy;
  card.className = ready ? 'node' : 'node off';
  card.querySelector('b').textContent = node.name + ' · ' + (!node.enabled ? 'Paused' : node.healthy ? 'Ready' : 'Down');
  card.querySelector('small').textContent = node.completed + ' served · ' + node.active + ' active · ' + node.failures + ' failed';
  const button = card.querySelector('button');
  button.textContent = node.enabled ? 'Pause' : 'Resume';
  button.setAttribute('aria-label',button.textContent + ' ' + node.name);
  button.onclick = () => change('/api/servers/' + node.id,{enabled:!node.enabled});
  paths[node.id].classList.toggle('busy',node.active > 0);
  paths[node.id].style.opacity = ready ? 1 : .2;
}
let sequence = 0;
async function refresh() {
  const current = ++sequence;
  try {
    const res = await fetch('/api/stats',{cache:'no-store'});
    const data = await res.json();
    if (current !== sequence || updating) return;
    el('live').textContent = '● Live';
    el('policy').value = data.policy;
    el('hint').textContent = hints[data.policy];
    data.servers.forEach(drawNode);
    el('ready').textContent = data.servers.filter(s => s.enabled && s.healthy).length + ' / 3 ready';
    for (const key of ['requests','success','errors']) el(key).textContent = data[key];
    el('active').textContent = data.servers.reduce((sum,s) => sum+s.active,0);
    const rows = document.querySelector('tbody');
    rows.replaceChildren();
    for (const entry of data.events) {
      const row = rows.insertRow();
      for (const value of [entry.route,entry.status,entry.ms+' ms']) row.insertCell().textContent = value;
    }
    el('empty').hidden = data.events.length > 0;
  } catch { el('live').textContent = 'Disconnected'; }
}
async function send(count) {
  el('one').disabled = el('burst').disabled = true;
  el('result').textContent = 'Sending…';
  const url = '/proxy/hello?delay_ms=' + el('speed').value;
  const results = await Promise.allSettled(Array.from({length:count}, () => fetch(url)));
  const ok = results.filter(r => r.status === 'fulfilled' && r.value.ok).length;
  el('result').textContent = ok + ' of ' + count + ' successful';
  el('one').disabled = el('burst').disabled = false;
  refresh();
}
el('speed').oninput = () => { el('delay').textContent = el('speed').value + ' ms'; };
el('policy').onchange = () => change('/api/routing',{policy:el('policy').value});
el('one').onclick = () => send(1);
el('burst').onclick = () => send(12);
refresh();
setInterval(() => { if (!document.hidden) refresh(); }, 750);
