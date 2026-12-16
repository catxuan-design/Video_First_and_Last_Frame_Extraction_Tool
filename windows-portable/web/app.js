'use strict';
const $ = id => document.getElementById(id);
let bridge, latest = {jobs: [], running: false}, signature = '', busy = false, polling = false;
let toastTimer;
function toast(message) { $('toast').textContent = message; $('toast').hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => $('toast').hidden = true, 6000); }
async function call(method, ...args) {
  try { if (!bridge) throw new Error('界面仍在连接，请稍候'); const result = await bridge[method](...args); if (result && result.jobs) render(result); return result; }
  catch (error) { toast(error.message || String(error)); return null; }
}
function node(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
function selectedMode() { return document.querySelector('input[name=mode]:checked').value; }
function modeLabels() {
  const mode = selectedMode(); $('example1').textContent = mode === 'last' ? '视频名称2.png' : '视频名称1.png';
  $('example2').hidden = mode !== 'both'; updateControls();
}
function updateControls() {
  const remaining = latest.jobs.filter(j => ['pending', 'error', 'cancelled'].includes(j.status)).length;
  const locked = !bridge || latest.running || latest.scanning || busy;
  ['dropzone','initial-folder','add-videos','add-folder'].forEach(id => $(id).disabled = locked);
  $('clear').disabled = !latest.jobs.length || latest.running || latest.scanning || busy;
  $('start').disabled = !bridge || !remaining || latest.running || latest.scanning || busy;
  $('start').hidden = latest.running; $('cancel').hidden = !latest.running;
  document.querySelectorAll('[name=mode]').forEach(e => e.disabled = latest.running || latest.scanning || busy);
  const done = latest.jobs.filter(j => j.status === 'success').length;
  $('selection-note').textContent = latest.running ? `正在处理 · 已完成 ${done} / ${latest.jobs.length}` : remaining ? `${remaining} 个视频等待提取` : latest.jobs.length ? '本批任务已完成' : '添加视频即可开始';
}
function render(state) {
  latest = state; $('dropzone').hidden = !!state.jobs.length; $('initial-folder').hidden = !!state.jobs.length; $('list-toolbar').hidden = !state.jobs.length; $('count').textContent = state.jobs.length; $('empty').hidden = !!state.jobs.length;
  $('release').textContent = `v${state.version} · by catxuan`;
  $('status').textContent = state.message || '准备就绪 · 请选择或拖入视频';
  const nextSignature = JSON.stringify(state.jobs);
  if (nextSignature !== signature) {
    signature = nextSignature; const fragment = document.createDocumentFragment();
    const labels = {pending:'等待提取', running:'提取中', success:'已完成', error:'失败', cancelled:'已停止'};
    state.jobs.forEach(job => {
      const card = node('article', 'job'); card.dataset.jobId = job.id;
      const top = node('div', 'job-top'); top.append(node('span', 'file-icon', job.name.split('.').pop().toUpperCase().slice(0,4)));
      const info = node('div', 'job-info'); const name = node('p', 'job-name', job.name); name.title = job.path;
      info.append(name, node('p', 'job-meta', `${(job.bytes / 1024 / 1024).toFixed(1)} MB · ${job.directory}`)); top.append(info, node('span', `badge ${job.status}`, labels[job.status]));
      const remove = node('button', 'remove', '×'); remove.setAttribute('aria-label', '移除 ' + job.name); remove.disabled = state.running || state.scanning; remove.onclick = () => call('remove', job.id); top.append(remove); card.append(top);
      if (job.error) card.append(node('p', 'job-error', job.error));
      if (job.status === 'running') card.append(node('div', 'job-progress'));
      if (job.outputs.length) {
        const results = node('div', 'results'); job.outputs.forEach(out => {
          const result = node('div', 'result'); const image = node('img'); image.src = `/result/${job.id}/${out.kind}`; image.alt = out.kind === 'first' ? '首帧预览' : '尾帧预览';
          result.append(image, node('span', '', out.name)); results.append(result);
        });
        const folder = node('button', 'folder', '打开文件夹'); folder.onclick = () => call('open_folder', job.id); results.append(folder); card.append(results);
      }
      fragment.append(card);
    });
    $('jobs').replaceChildren(fragment);
  }
  updateControls();
}
async function initialize() {
  if (bridge) return;
  if (document.readyState !== 'complete') return;
  bridge = window.pywebview?.api;
  if (!bridge) return;
  const choose = async method => { busy = true; updateControls(); $('status').textContent = '正在添加，请稍候…'; try { await call(method); } finally { busy = false; updateControls(); } };
  $('dropzone').onclick = $('add-videos').onclick = () => choose('choose_files');
  $('initial-folder').onclick = $('add-folder').onclick = () => choose('choose_folder');
  $('clear').onclick = () => call('clear');
  $('start').onclick = () => call('start', selectedMode());
  $('cancel').onclick = () => call('cancel');
  document.querySelectorAll('[name=mode]').forEach(e => e.addEventListener('change', modeLabels));
  let dragDepth = 0;
  document.addEventListener('dragenter', e => { e.preventDefault(); dragDepth++; if (!latest.running && !latest.scanning) document.body.classList.add('dragging'); });
  document.addEventListener('dragover', e => e.preventDefault());
  document.addEventListener('dragleave', e => { e.preventDefault(); dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) document.body.classList.remove('dragging'); });
  document.addEventListener('drop', e => { e.preventDefault(); dragDepth = 0; document.body.classList.remove('dragging'); });
  const state = await call('snapshot'); if (!state) return;
  document.title = `视频首尾帧提取工具 v${state.version}`;
  modeLabels();
  const bounds = $('dropzone').getBoundingClientRect();
  const ready = await call('mark_ready', {domReady: document.readyState === 'complete', width: bounds.width, height: bounds.height, handlersBound: true});
  window.frameExtractorReady = !!ready?.ready;
  setInterval(async () => {
    if (polling || busy) return; polling = true;
    try { const s = await bridge.snapshot(); render(s); } catch (e) { $('status').textContent = '本地程序连接中断，请重新打开软件'; }
    finally { polling = false; }
  }, 500);
}
window.addEventListener('pywebviewready', initialize);
window.addEventListener('load', initialize);
