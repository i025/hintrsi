'use strict';
const D = window.REVIEW_DATA;
const ZH = window.REVIEW_TRANSLATIONS || {metadata:{version:"pending"},texts:{}};
const KEY = D.schema + ':' + D.experiment;
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const now = () => new Date().toISOString();
const models = {terra:'6.1 Terra',astra:'6 Astra',sol:'6.1 Sol'};
const statusNames = {complete:'完整完成',completed:'完成',partial:'部分完成',failed:'失败',incomplete:'未完整完成',prepared:'准备中',running:'正在运行',reported:'有实际输出',missing:'未产生',not_started:'未启动'};
const sources = {};
let mode = 'pairs', index = 0, answers = {}, exposures = {}, revealed = new Set();
try { const local = JSON.parse(localStorage.getItem(KEY) || '{}'); answers = local.annotations || {}; exposures = local.exposures || {}; } catch (_) { $('saveState').textContent = '本地进度未能读取，请导入备份'; }
for (const p of D.pairs) sources['pair:' + p.id] = {kind:'pair_preference',record:p};
for (const r of D.runs) {
  sources['run:' + r.id] = {kind:'student_review',record_id:r.id,source:r.image};
  const a = r.human.active;
  for (const group of ['main_defects','additional_observations','technical_findings'])
    (a?.feedback?.[group] || []).forEach((item,i) => sources[`human:${r.id}:${group}:${item.id || i}`] = {kind:'evaluator_finding',record_id:r.id,source:a.source,group,original:item});
}
for (const t of D.teachers) {
  sources['teacher:' + t.id] = {kind:'teacher_guidance',record_id:t.id,source:t.evidence_record};
  (t.diagnosis?.observations || []).forEach((item,i) => sources[`teacher:${t.id}:observation:${item.id || i}`] = {kind:'teacher_observation',record_id:t.id,source:t.evidence_record,original:item});
}
function registerModel(key, record, value) {
  sources[key] = {kind:'model_information_review',record_id:record,original:value,translation_version:ZH.metadata.version};
}
for (const r of D.runs) {
  registerModel('model:'+r.id+':human',r.id,r.human.active?.feedback);
  registerModel('model:'+r.id+':protocol',r.id,r.protocol);
  for (const attempt of ['rgb_original','rgb_supplement']) {
    registerModel('model:'+r.id+':'+attempt,r.id,r[attempt]);
    for (const [field,value] of Object.entries(r[attempt]?.result || {}))
      registerModel('model:'+r.id+':'+attempt+':'+field,r.id,value);
  }
}
for (const t of D.teachers) {
  for (const field of ['diagnosis','result']) registerModel('model:'+t.id+':'+field,t.id,t[field]);
  registerModel('model:'+t.id+':initial_hint',t.id,t.documents.find(d=>d.title==='初始完整 Hint')?.text);
  if (t.compression) {
    registerModel('model:'+t.id+':hint',t.id,t.compression.hint.text);
    registerModel('model:'+t.id+':compression',t.id,t.compression.result);
    registerModel('model:'+t.id+':boundary',t.id,t.compression.boundary);
  }
}
function translated(value) {
  if (typeof value === 'string') return ZH.texts[value] || value;
  return value;
}
function chineseRecord(value) {
  if (value == null) return '<span class="muted">未提供／未知</span>';
  if (Array.isArray(value)) return value.length ? '<ol>'+value.map(v=>'<li>'+chineseRecord(v)+'</li>').join('')+'</ol>' : '<span class="muted">空列表（不表示已确认没有问题）</span>';
  if (typeof value === 'object') return '<dl class="translated-record">'+Object.entries(value).map(([k,v])=>'<dt>'+esc(translated(k))+'</dt><dd>'+chineseRecord(v)+'</dd>').join('')+'</dl>';
  if (typeof value === 'boolean') return value ? '是' : '否';
  return '<span class="translated-text">'+esc(translated(value))+'</span>';
}
function bilingual(value) {
  return `<div class="translation"><div class="translation-label">${ZH.metadata.status === 'partial_preview' ? '中文对照预览 · 正文翻译尚未完成，未翻译处保留英文' : '中文阅读版 · 机器翻译，需结合原文核对'}</div>${chineseRecord(value)}</div>${rawOriginal('展开英文原文／完整原始字段',value)}`;
}
function modelInfo(key,title,value) {
  if (value == null) return `<p class="muted">${esc(title)}：未提供。</p>`;
  return `<details class="model-info"><summary>${esc(title)} · 中文对照与我的修正</summary>${bilingual(value)}<section class="model-opinion"><h4>我对这份模型信息的判断</h4>${choices(key,'verdict',[['agree','认可'],['partial','部分认可'],['disagree','不认可'],['uncertain','无法判断']])}${note(key,'opinion','我的看法与理由')}${note(key,'correction','我建议改成／需要补充的内容')}${confirm(key)}</section></details>`;
}
function rgbInfo(r,attempt) {
  const value = r[attempt]; if (!value) return '';
  const title = attempt === 'rgb_supplement' ? '额外 RGB 补评（独立保留）' : '原 RGB 评价（不等于你的偏好）';
  return `<section class="rgb-info"><h4>${title}</h4>${modelInfo('model:'+r.id+':'+attempt,'整体评价与原始状态',value)}<details><summary>按具体评价维度填写看法与修正</summary>${Object.entries(value.result || {}).filter(([k])=>k!=='annotation_kind').map(([k,v])=>modelInfo('model:'+r.id+':'+attempt+':'+k,translated(k),v)).join('')}</details></section>`;
}
function revealedRunInfo(r) {
  const a=r.human.active;
  return `${modelInfo('model:'+r.id+':human','人类对齐评价完整输出',a?.feedback)}<details><summary>逐条审核模型提出的问题</summary>${['main_defects','additional_observations','technical_findings'].map(group=>(a?.feedback?.[group]||[]).map((item,i)=>finding('human:'+r.id+':'+group+':'+(item.id||i),item,a.evidence)).join('')).join('')}</details>${rgbInfo(r,'rgb_original')}${rgbInfo(r,'rgb_supplement')}${modelInfo('model:'+r.id+':protocol','渲染协议检查',r.protocol)}`;
}
function run(id) { return D.runs.find(r => r.id === id); }
function toast(message) { $('toast').textContent = message; $('toast').style.display = 'block'; setTimeout(() => $('toast').style.display = 'none', 3500); }
function payload() { return {schema:D.schema,experiment:D.experiment,annotation_kind:'human_entered',exported_at:now(),data_generated_at:D.generated_at,translation_version:ZH.metadata.version,annotations:answers,exposures}; }
function localSave() {
  try { localStorage.setItem(KEY, JSON.stringify(payload())); $('saveState').textContent = '已保存到本浏览器；可保存到项目'; }
  catch (_) { $('saveState').textContent = '浏览器保存失败，请立即导出标注'; }
  counts();
}
function update(key, field, value) {
  answers[key] = {...(answers[key] || {}),[field]:value,updated_at:now(),source:sources[key],translation_version_seen:ZH.metadata.version};
  localSave();
}
function choices(key, field, options) {
  return `<div class="choices">${options.map(([value,title]) => `<label class="choice"><input type="radio" name="${esc(key + ':' + field)}" data-key="${esc(key)}" data-field="${field}" value="${value}" ${answers[key]?.[field] === value ? 'checked' : ''}>${title}</label>`).join('')}</div>`;
}
function note(key, field, title) { return `<label class="field">${title}<textarea data-key="${esc(key)}" data-field="${field}" placeholder="你的判断；留空表示尚未提供">${esc(answers[key]?.[field] || '')}</textarea></label>`; }
function confirm(key) { return `<div class="confirm"><label class="check"><input type="checkbox" data-key="${esc(key)}" data-field="reviewed" ${answers[key]?.reviewed ? 'checked' : ''}>我已完成这一项的审核</label></div>`; }
function badge(status) { return `<span class="badge ${['complete','completed'].includes(status) ? 'good' : 'warn'}">${esc(statusNames[status] || translated(status) || '尚无结果')}</span>`; }
function link(url, title) { return url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(title)}</a>` : ''; }
function rawOriginal(title, value) { return `<details><summary>${esc(title)}</summary><pre>${esc(typeof value === 'string' ? value : JSON.stringify(value, null, 2))}</pre></details>`; }
function raw(title,value) { return `<details><summary>${esc(title)}</summary>${bilingual(value)}</details>`; }
function doc(document) {
  if (document?.text == null) return '';
  const full = ZH.texts[document.text], overview = ZH.documents?.[document.text];
  const reading = full || overview;
  return `<details><summary>${esc(document.title.replace(/Prompt/g,'提示词（Prompt）').replace(/Hint/g,'指导（Hint）'))}</summary>${reading ? `<div class="translation"><div class="translation-label">${full ? '中文阅读版 · 机器翻译' : '中文概述 · 阅读辅助，不是逐句翻译'}</div><div class="translated-text">${esc(reading)}</div></div>` : '<p class="muted">原始技术文档；文件路径、代码与编号保留原样。</p>'}${rawOriginal('展开完整原文',document.text)}${link(document.url,'打开完整原文件')}</details>`;
}
function image(url,title) { return `<figure><figcaption>${esc(title)}<button data-zoom="${esc(url || '')}" data-title="${esc(title)}">放大</button></figcaption>${url ? `<img src="${esc(url)}" data-zoom="${esc(url)}" data-title="${esc(title)}" alt="${esc(title)}" loading="lazy">` : '<div class="empty">没有交付图片</div>'}</figure>`; }
function exposure(id) { exposures[id] = {first_seen_at:exposures[id]?.first_seen_at || now(),last_seen_at:now(),kind:'model_feedback_revealed'}; localSave(); }
function evidenceGallery(records, title = '实际检查图与工具证据') {
  if (!records?.length) return '<p class="muted">没有可用的检查记录；不代表场景没有问题。</p>';
  return `<details><summary>${esc(title)}（${records.length} 项）</summary>${records.map(e => `<section class="finding"><h3>${esc(e.qualified_id || e.id)} · ${esc(translated(e.kind))}</h3><div class="inspection-grid">${e.images.map(url => image(url,e.id + ' 检查图')).join('')}</div><div class="download-row">${e.files.filter(f => f.url).map(f => link(f.url,f.name.split('/').pop())).join('')}</div>${raw('完整工具记录、结果与模型可见性',e.source_record)}</section>`).join('')}</details>`;
}
function finding(key, item, records, teacher = false) {
  const referenced = item.evidence_ids || [];
  const pool = teacher ? D.teachers.flatMap(t => t.evidence) : (records || []);
  const relevant = pool.filter(e => referenced.some(id => id.includes(':') ? id === e.qualified_id : (records || []).includes(e) && id === e.id));
  return `<article class="finding"><div class="finding-top"><h3>${esc(item.id || '观察')} ${esc(translated(item.object_description || ''))}</h3><span class="badge">${teacher ? '教师观察' : '模型评价'}</span></div>${bilingual(item)}<p class="muted">原始重要性：${esc(item.priority ?? '未给出')}；严重性：${esc(translated(item.severity ?? '未给出'))}；置信度：${esc(item.confidence ?? '未给出')}；可见范围：${esc(translated(item.visibility_scope ?? '见完整记录'))}</p>${item.uncertainty ? `<p class="key-point">原始不确定性：${esc(translated(item.uncertainty))}</p>` : ''}<div class="evidence-links"><span class="muted">引用：</span>${referenced.map(id => `<span class="badge">${esc(id)}</span>`).join('') || '<span class="muted">无显式编号</span>'}</div><label class="field">这个判断符合你看到的情况吗？</label>${choices(key,'verdict',[['agree','成立'],['partial','部分成立'],['disagree','不成立'],['uncertain','无法判断']])}<label class="field">你认为它应该优先处理吗？</label>${choices(key,'importance',[['high','高优先级'],['medium','中优先级'],['low','低优先级'],['not_a_problem','不应算问题'],['uncertain','无法判断']])}${note(key,'opinion','我的看法与理由')}${note(key,'correction','你的修正、依据或遗漏信息')}${relevant.length ? evidenceGallery(relevant,'这条判断引用的实际工具证据') : '<p class="muted">参考图／交付图在页面上方；更多轨迹引用可在完整证据与原始记录中核对。</p>'}</article>`;
}
function list() {
  let items = mode === 'pairs' ? D.pairs : mode === 'human' ? D.runs : mode === 'teacher' ? D.teachers : [];
  return items.filter(x => ($('arm').value === 'all' || x.arm === $('arm').value) && (!$('pending').checked || !answers[(mode === 'pairs' ? 'pair:' : mode === 'human' ? 'run:' : 'teacher:') + x.id]?.reviewed));
}
function counts() {
  const complete = Object.values(answers).filter(a => a.reviewed).length;
  $('progress').textContent = `${complete} 项已确认 · ${Object.keys(answers).length} 条人工记录`;
}
function titleFor(x) { return mode === 'pairs' ? `${models[x.arm]} · 第 ${x.round} 轮` : mode === 'human' ? `${models[x.arm]} · ${x.label}` : x.stage === 'initial-shared' ? '公共初始教师' : `${models[x.arm]} · ${x.stage.replace('review-','复盘 ')}`; }
function setHeader(kicker,title,intro) { $('kicker').textContent = kicker; $('title').textContent = title; $('intro').textContent = intro; }
function pairView(p) {
  const a = run(p.left), b = run(p.right), key = 'pair:' + p.id;
  setHeader('先看图，再看模型意见',`${models[p.arm]} · 第 ${p.round} 轮配对`,'先按你自己的标准比较。左右位置并不固定对应 F/H；展开后会显示真实身份。');
  return `<div class="images triple">${image(a.reference,'参考 RGB')}${image(a.image,'结果 A')}${image(b.image,'结果 B')}</div><section class="card"><h2>你的偏好</h2><label class="field">哪一个更接近参考场景？</label>${choices(key,'fidelity',[['A','A 更接近'],['B','B 更接近'],['tie','相近'],['uncertain','无法判断']])}<label class="field">综合你的要求，你更愿意保留哪个结果？</label>${choices(key,'preference',[['A','保留 A'],['B','保留 B'],['tie','没有偏好'],['neither','两个都不满意'],['uncertain','暂不判断']])}${note(key,'reason','影响你选择的具体问题与优点')}${note(key,'priority','下一步最希望改进什么？')}${confirm(key)}</section><section class="card"><button data-reveal="${p.id}">${revealed.has(p.id) ? '已展开模型信息' : '展开身份与实际评价'}</button><p class="muted">展开动作会记录，便于区分看过模型意见后的标注；本页面不声称严格盲评。</p>${revealed.has(p.id) ? `<div class="two-columns"><div><h3>A · ${esc(a.id)}</h3>${badge(a.human.active?.status)}${revealedRunInfo(a)}</div><div><h3>B · ${esc(b.id)}</h3>${badge(b.human.active?.status)}${revealedRunInfo(b)}</div></div>` : ''}</section>`;
}
function regions(r,key) {
  const saved = answers[key]?.regions || [];
  return `<div class="region-tools"><button id="markRegion">在重建图上圈问题</button><button id="clearRegions">清除当前圈选</button><span>拖动矩形；可在文字中按区域编号说明。</span></div><div class="images"><figure><figcaption>参考 RGB</figcaption><img src="${esc(r.reference)}" data-zoom="${esc(r.reference)}" data-title="参考 RGB" alt="参考 RGB"></figure><figure><figcaption>实际重建 · ${esc(r.id)}</figcaption><div id="regionCanvas" class="region-wrap"><img src="${esc(r.image)}" data-zoom="${esc(r.image)}" data-title="${esc(r.id)}" alt="实际重建">${saved.map((b,i) => `<div class="region" style="left:${b[0]*100}%;top:${b[1]*100}%;width:${(b[2]-b[0])*100}%;height:${(b[3]-b[1])*100}%"><span class="region-label">${i+1}</span></div>`).join('')}</div></figure></div>`;
}
function humanView(r) {
  const key = 'run:' + r.id, a = r.human.active;
  setHeader('独立人类对齐评价器',`${models[r.arm]} · ${r.label}`,'这里核对评价器是否找对问题、判断重要性是否符合你。中文为阅读辅助，英文原文完整保留。你可以逐条填写自己的看法和修正。');
  return `${regions(r,key)}<section class="card"><h2>先写下你自己的判断</h2>${note(key,'overall','这张图最主要的问题与值得保留的部分')}${note(key,'missing','评价器遗漏了哪些问题？可引用圈选区域编号')}${confirm(key)}</section><section class="card"><div class="actions"><h2>实际模型评价</h2>${badge(a?.status)}<span class="muted">评价器：${esc(a?.summary?.model || a?.sdk?.model || "未知")} / ${esc(translated(a?.summary?.reasoning_effort || a?.sdk?.reasoning_effort || "未知"))}</span><button data-reveal="${r.id}">${revealed.has(r.id) ? '已展开' : '展开并核对全部问题'}</button></div>${!revealed.has(r.id) ? '<p class="muted">建议先记录上方意见，再展开模型判断。</p>' : a?.feedback ? `<div class="notice">原始输出：${esc(a.kind === 'continuation' ? '2026-12-04 续评' : '首次评价')}。状态如为部分／失败，应结合检查覆盖度阅读；空列表不表示没有缺陷。</div>${['main_defects','additional_observations','technical_findings'].map((group,i) => `<h3>${['主要缺陷','额外观察','技术发现'][i]}</h3>${(a.feedback[group] || []).map((item,j) => finding(`human:${r.id}:${group}:${item.id || j}`,item,a.evidence)).join('') || '<p class="muted">该字段没有条目。</p>'}`).join('')}${raw('整体不确定性与限制',a.feedback.uncertainties || a.feedback.limitations)}${modelInfo('model:'+r.id+':human','整体评价（含覆盖范围和不确定性）',a.feedback)}${evidenceGallery(a.evidence)}${a.documents.map(doc).join('')}` : '<p class="muted">本项还没有可用的完整反馈。已有失败尝试保存在下方，不补造结论。</p>'}</section><section class="card"><h2>过程与全部尝试</h2><div class="images">${r.checkpoints.map((c,i) => image(c.image,'实际检查点 ' + (i+1))).join('')}</div>${raw('学生执行状态与交付状态',{execution:r.status,delivery:r.delivery})}${raw('学生实际调用与成本',r.costs)}${raw('学生观察、修订与最终版本选择',r.workflow)}${raw('实际渲染协议检查',r.protocol)}${rgbInfo(r,'rgb_original')}${rgbInfo(r,'rgb_supplement')}${r.human.attempts.map(t => `<details><summary>${esc(translated(t.kind))} · ${esc(statusNames[t.status] || translated(t.status))}</summary>${raw('运行状态与实际成本',t.summary || t.sdk)}${doc(t.documents[0])}<div class="download-row">${link(t.raw,'完整评价输出')}${link(t.trajectory,'原始 SDK 轨迹')}</div></details>`).join('')}<div class="download-row">${link(r.code,'build.py')}${link(r.scene,'scene.blend')}${link(r.raw_trajectory,'学生原始 SDK 轨迹')}${link(r.technical,'完整技术评价')}</div>${doc(r.student_prompt)}${doc(r.student_hint)}</section>`;
}
function teacherView(t) {
  const current = run(t.run_id), next = run(t.next_run), key = 'teacher:' + t.id;
  setHeader('合并人类对齐教师',t.stage === 'initial-shared' ? '初始教师 · 公共完整 Hint' : `${models[t.arm]} · ${t.stage.replace('review-','复盘 ')}`,'教师诊断、真实检查、累计经验和压缩指导一起核对。教师可有不确定或错误的判断；这里不强制认可它的结论。');
  return `<div class="images ${current && next ? 'triple' : ''}">${image(current?.reference || D.runs[0].reference,'参考 RGB')}${current ? image(current.image,'本次教师复盘的 ' + current.label) : ''}${next ? image(next.image,'收到指导后独立重建的 ' + next.label) : ''}</div><section class="card"><h2>教师实际诊断</h2>${badge(t.status?.status)}<p class="muted">教师实际模型：${esc(t.status?.model || "未知")} / ${esc(translated(t.status?.reasoning_effort || "未知"))}；页面分支名称指学生模型。</p>${t.result?.key_error_summary ? `<p class="key-point">${esc(translated(t.result.key_error_summary))}</p>` : ''}${(t.diagnosis?.observations || []).map((item,i) => finding(`teacher:${t.id}:observation:${item.id || i}`,item,t.evidence,true)).join('')}${modelInfo('model:'+t.id+':diagnosis','教师优先级、覆盖范围和不确定性',t.diagnosis)}${modelInfo('model:'+t.id+':result','教师完整反馈与历史经验',t.result)}${evidenceGallery(t.evidence)}${t.documents.map(d=>d.title==='初始完整 Hint' && d.text ? modelInfo('model:'+t.id+':initial_hint','初始完整 Hint',d.text) : ['教师完整结果','教师完整诊断'].includes(d.title) ? '' : doc(d)).join('')}${raw('教师实际会话与成本',{session:t.status,costs:t.costs})}${raw('完整工具调用与结果',t.tool_calls)}<div class="download-row">${link(t.evidence_record,'完整教师证据索引')}${link(t.trajectory,'教师完整 SDK 轨迹')}${current ? link(current.code,'本次被复盘的学生源码') + link(current.scene,'本次被复盘的场景') : ''}</div></section>${t.compression ? `<section class="card"><h2>从教师复盘到学生 Hint</h2><p class="muted">完整保留压缩结果、警告与来源映射；下一轮只接收语言指导，不继承上轮场景。</p>${modelInfo('model:'+t.id+':hint','下一轮学生收到的 Hint',t.compression.hint.text)}${modelInfo('model:'+t.id+':compression','压缩结果与完整保留／删减映射',t.compression.result)}${modelInfo('model:'+t.id+':boundary','信息边界检查',t.compression.boundary)}${raw('压缩器实际成本',t.compression.costs)}${doc(t.compression.prompt)}${link(t.compression.trajectory,'压缩器原始 SDK 轨迹')}${next ? raw('下一轮实际观察、修订和选版',next.workflow) : ''}</section>` : ''}<section class="card"><h2>你对这次教师指导的判断</h2><label class="field">重点是否符合你最希望改进的地方？</label>${choices(key,'focus',[['aligned','重点一致'],['partial','部分一致'],['misaligned','重点偏了'],['uncertain','无法判断']])}<label class="field">指导是否清楚、可用于改进？</label>${choices(key,'guidance',[['useful','清楚且有用'],['partial','部分有用'],['unhelpful','没有帮助'],['harmful','可能误导'],['uncertain','无法判断']])}${note(key,'correction','教师应该纠正、保留或补充什么？')}${note(key,'outcome','结合下一轮图片：哪些问题解决了，哪些仍然存在或变差？')}${confirm(key)}</section>`;
}
function summaryView() {
  setHeader('保存真实人类意见','标注、完整记录与下一步','所有标注都由你主动填写。保存不会训练模型、改变冻结评价标准或把新意见送回本批学生。');
  const reviewed = Object.values(answers).filter(a => a.reviewed).length;
  return `<div class="stats"><div class="stat"><strong>${D.runs.length}</strong><span>真实学生交付</span></div><div class="stat"><strong>${D.runs.filter(r => r.human.active?.status === 'complete').length} / 21</strong><span>完整人类对齐评价</span></div><div class="stat"><strong>${D.teachers.length}</strong><span>初始教师与复盘阶段</span></div><div class="stat"><strong>${reviewed}</strong><span>你已确认的审核项</span></div></div><section class="card"><h2>保存与导出</h2><p>浏览器会自动保存进度；“保存到项目”会在本地工程中保存一份新的版本。JSON 可恢复全部判断、圈选和来源；CSV 便于整理。</p><div class="actions"><button class="primary" id="summarySave">保存到项目</button><button id="summaryExport">导出完整 JSON</button><button id="csvExport">导出 CSV</button><button id="refreshData">刷新实验结果</button></div><div class="notice">只有你的实际标注才是人类对齐数据。未填写字段保留未知；模型意见、助手说明和人类标签分别记录。下一次改进需基于这些标签建立新版本，不能回写本批历史结果。</div>${rawOriginal('当前真实人工记录（保持你填写的原文）',answers)}</section><section class="card"><h2>全部运行索引</h2><table><thead><tr><th>学生</th><th>交付</th><th>独立人类对齐</th><th>原始记录</th></tr></thead><tbody>${D.runs.map(r => `<tr><td>${esc(r.id)}</td><td>${badge(r.status.status)}</td><td>${badge(r.human.active?.status)}</td><td>${link(r.human.active?.raw,'评价 JSON')} ${link(r.code,'源码')} ${link(r.scene,'场景')}</td></tr>`).join('')}</tbody></table></section><section class="card"><h2>当前冻结的人类对齐知识</h2><p class="muted">供你审核其原则是否合适；本次补评保持原版本。</p>${D.frozen_knowledge.map(doc).join('')}</section><section class="card"><h2>范围与限制</h2><p>中文翻译用于辅助阅读，不是新的评价。长 Prompt 和技术说明提供中文概述；英文全文、路径、代码、模型名称和证据编号保留，便于核对。你的看法与修正单独记录，不会覆盖模型原始结果。</p><ul>${D.limits.map(x => `<li>${esc(x)}</li>`).join('')}</ul><p>数据生成时间：${new Date(D.generated_at).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})}（北京时间）</p><div class="download-row">${link('data.json','全部网页数据')}${link('asset_manifest.json','原始文件与网页文件映射')}</div>${doc(D.completion_report)}${link(D.completion_records,'全部完成记录与逐会话成本')}${raw('补评计划与预算来源',D.completion_plan)}</section>`;
}
function bind() {
  document.querySelectorAll('[data-key]').forEach(el => {
    el.addEventListener(el.tagName === 'TEXTAREA' ? 'input' : 'change', () => update(el.dataset.key,el.dataset.field,el.type === 'checkbox' ? el.checked : el.value));
  });
  document.querySelectorAll('[data-zoom]').forEach(el => el.addEventListener('click',() => {
    if ($('regionCanvas')?.classList.contains('marking') || !el.dataset.zoom) return;
    $('zoomImage').src = el.dataset.zoom; $('zoomTitle').textContent = el.dataset.title; $('zoom').showModal();
  }));
  document.querySelectorAll('[data-reveal]').forEach(el => el.onclick = () => { revealed.add(el.dataset.reveal); exposure(el.dataset.reveal); render(); });
  if ($('regionCanvas')) bindRegions();
  if ($('summarySave')) $('summarySave').onclick = saveServer;
  if ($('summaryExport')) $('summaryExport').onclick = exportJSON;
  if ($('csvExport')) $('csvExport').onclick = exportCSV;
  if ($('refreshData')) $('refreshData').onclick = () => location.reload();
}
function bindRegions() {
  const area = $('regionCanvas'), r = list()[index], key = 'run:' + r.id;
  let origin = null, box = null;
  $('markRegion').onclick = () => { area.classList.toggle('marking'); $('markRegion').textContent = area.classList.contains('marking') ? '结束圈选' : '在重建图上圈问题'; };
  $('clearRegions').onclick = () => { update(key,'regions',[]); render(); };
  const position = e => { const b = area.getBoundingClientRect(); return [Math.max(0,Math.min(1,(e.clientX-b.left)/b.width)),Math.max(0,Math.min(1,(e.clientY-b.top)/b.height))]; };
  area.onpointerdown = e => { if (!area.classList.contains('marking')) return; e.preventDefault(); origin = position(e); box = document.createElement('div'); box.className = 'region'; area.appendChild(box); area.setPointerCapture(e.pointerId); };
  area.onpointermove = e => { if (!origin) return; const p = position(e); Object.assign(box.style,{left:Math.min(origin[0],p[0])*100+'%',top:Math.min(origin[1],p[1])*100+'%',width:Math.abs(p[0]-origin[0])*100+'%',height:Math.abs(p[1]-origin[1])*100+'%'}); };
  area.onpointerup = e => { if (!origin) return; const p = position(e), b = [Math.min(origin[0],p[0]),Math.min(origin[1],p[1]),Math.max(origin[0],p[0]),Math.max(origin[1],p[1])].map(n => Math.round(n*10000)/10000); if (b[2]-b[0]>.005 && b[3]-b[1]>.005) { update(key,'regions',[...(answers[key]?.regions || []),b]); box.innerHTML = `<span class="region-label">${answers[key].regions.length}</span>`; } else box.remove(); origin = null; };
  area.onpointercancel = () => { if (origin) box.remove(); origin = null; };
}
function render() {
  const items = list(); index = Math.max(0,Math.min(index,items.length-1)); const current = items[index];
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('active',b.dataset.mode === mode));
  $('counter').textContent = mode === 'summary' ? '' : `${items.length ? index+1 : 0} / ${items.length}`;
  $('prev').disabled = index <= 0 || mode === 'summary'; $('next').disabled = index >= items.length-1 || mode === 'summary';
  $('caseList').innerHTML = items.map((x,i) => `<button class="case ${i === index ? 'selected' : ''} ${answers[(mode === 'pairs' ? 'pair:' : mode === 'human' ? 'run:' : 'teacher:')+x.id]?.reviewed ? 'done' : ''}" data-index="${i}">${esc(titleFor(x))}</button>`).join('');
  document.querySelectorAll('[data-index]').forEach(b => b.onclick = () => { index = Number(b.dataset.index); render(); });
  if (mode === 'summary') $('content').innerHTML = summaryView();
  else if (!current) { setHeader('筛选结果','没有待审核条目','可以切换模型或取消“仅看未确认”。'); $('content').innerHTML = '<div class="card empty">当前筛选没有记录。</div>'; }
  else $('content').innerHTML = mode === 'pairs' ? pairView(current) : mode === 'human' ? humanView(current) : teacherView(current);
  bind(); counts();
}
function download(name,text,type) { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text],{type})); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href),2000); }
function exportJSON() { download('scene-human-review-'+new Date().toISOString().replace(/[:.]/g,'-')+'.json',JSON.stringify(payload(),null,2),'application/json'); }
function exportCSV() {
  const keys = ['record_id','kind','reviewed','verdict','importance','fidelity','preference','focus','guidance','reason','opinion','overall','missing','priority','correction','outcome','regions','translation_version_seen','updated_at'];
  const rows = [keys,...Object.entries(answers).map(([id,a]) => keys.map(k => k === 'record_id' ? id : k === 'kind' ? a.source?.kind : k === 'regions' ? JSON.stringify(a.regions || []) : a[k]))];
  const cell = v => { let s = String(v ?? ''); if (/^[=+@-]/.test(s)) s = "'"+s; return '"'+s.replace(/"/g,'""')+'"'; };
  download('scene-human-review.csv','\ufeff'+rows.map(r => r.map(cell).join(',')).join('\r\n'),'text/csv;charset=utf-8');
}
async function saveServer() {
  try {
    const response = await fetch('/api/annotations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload())});
    if (!response.ok) throw Error('HTTP '+response.status);
    const result = await response.json(); $('saveState').textContent = '已保存到项目 · '+new Date().toLocaleTimeString('zh-CN',{timeZone:'Asia/Shanghai'}); toast('项目已保存新版本：'+result.saved);
  } catch (_) { $('saveState').textContent = '项目保存失败；浏览器进度仍保留'; toast('请通过本地服务器打开，或先导出 JSON 备份。'); }
}
function merge(data) {
  if (data.schema !== D.schema || data.experiment !== D.experiment) throw Error('不是本批工作台的标注文件');
  for (const [id,value] of Object.entries(data.annotations || {})) {
    if (!sources[id]) continue;
    if (!answers[id] || (value.updated_at || '') >= (answers[id].updated_at || '')) answers[id] = {...value,source:sources[id]};
  }
  exposures = {...(data.exposures || {}),...exposures};
}
document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { mode = b.dataset.mode; index = 0; render(); });
$('arm').onchange = $('pending').onchange = () => { index = 0; render(); };
$('prev').onclick = () => { index--; render(); }; $('next').onclick = () => { index++; render(); };
$('export').onclick = exportJSON; $('saveServer').onclick = saveServer; $('importButton').onclick = () => $('importFile').click();
$('importFile').onchange = async e => { try { merge(JSON.parse(await e.target.files[0].text())); localSave(); render(); toast('已导入并合并标注'); } catch (error) { toast(error.message); } e.target.value = ''; };
$('closeZoom').onclick = () => $('zoom').close();
render();
fetch('/api/annotations').then(r => r.ok ? r.json() : null).then(data => { if (data?.schema) { merge(data); localSave(); render(); $('saveState').textContent = Object.keys(answers).length ? '项目标注已载入；浏览器也保留副本' : '尚未填写人类标注'; } else $('saveState').textContent = '尚未填写人类标注'; }).catch(() => { $('saveState').textContent = '本地文件模式：请导出 JSON 保存'; });
