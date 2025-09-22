
async function fetchFindings() {
  const svc = document.getElementById('service-filter').value.trim();
  const risk = document.getElementById('risk-filter').value;
  const url = `/api/findings?service=${encodeURIComponent(svc)}&risk=${encodeURIComponent(risk)}`;
  const res = await fetch(url);
  return await res.json();
}

function renderFindings(items) {
  const cont = document.getElementById('findings');
  cont.innerHTML = '';
  const tpl = document.getElementById('finding-tpl');
  items.forEach(f => {
    const node = tpl.content.cloneNode(true);
    node.querySelector('.risk').textContent = f.risk;
    node.querySelector('.risk').classList.add(f.risk);
    node.querySelector('.service').textContent = f.service;
    node.querySelector('.endpoint').textContent = f.endpoint;
    node.querySelector('.evidence').textContent = JSON.stringify(f.evidence, null, 2);
    node.querySelector('.btn-plan').addEventListener('click', async () => {
      const resp = await fetch(`/api/plan/${encodeURIComponent(f.service)}`, {method:'POST'});
      const plan = await resp.json();
      node.querySelector('.plan').innerHTML = `<pre>${JSON.stringify(plan, null, 2)}</pre>`;
    });
    cont.appendChild(node);
  });
}

document.getElementById('btn-refresh').addEventListener('click', async () => {
  renderFindings(await fetchFindings());
});

document.getElementById('btn-watch').addEventListener('click', async () => {
  const samples = []; // optionally include live samples here
  await fetch('/api/watch/start', { method:'POST', body: JSON.stringify(samples)});
  renderFindings(await fetchFindings());
});

renderFindings([]);
