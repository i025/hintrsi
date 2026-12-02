"""Create a private, partial-safe Chinese pilot report and blind image review page.

Only actual artifacts are shown. The private mapping and copied review images
are written outside the repository. Held-out image paths are not accessed until
the pilot has frozen all three versions.
"""
import argparse
from collections import defaultdict
from datetime import datetime,timezone
import html
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'harness'))
from global_budget import GlobalBudget


def read(path,default=None):
    path=Path(path)
    if not path.is_file():return default
    try:return json.loads(path.read_text())
    except (ValueError,OSError):return default


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def label(value):return '未知/未记录' if value is None else str(value)


def link(path,title):
    if not path:return title+'：未产生'
    path=Path(path)
    return '['+title+']('+str(path)+')' if path.exists() else title+'：未产生'


def study_jobs(study,allow_final):
    rows=[]
    for round_record in study.get('rounds',[]):
        rows += [('开发/探索',job) for job in round_record.get('jobs',[])]
        for candidate in round_record.get('candidates',[]):
            comparison=candidate.get('comparison')
            pairs=(read(comparison,{}) or {}).get('pairs',[]) if comparison else []
            for pair in pairs:
                for side in ('parent','candidate'):
                    attempt=(pair.get(side) or {}).get('attempt')
                    if attempt:rows.append(('选择',attempt))
            number=candidate.get('index');round_number=round_record.get('round')
            if isinstance(number,int) and isinstance(round_number,int):
                validation=Path(study['_directory'])/'rounds'/('R'+str(round_number).zfill(3))/'candidates'/('C'+str(number).zfill(2))/'paired_validation/validation.json'
                rows += [('选择',job) for job in (read(validation,{}) or {}).get('jobs',[])]
    if allow_final:
        final=study.get('_directory')
        data=read(Path(final)/'final_test/results.json',{}) or {}
        rows += [('迁移',job) for job in data.get('jobs',[])]
        configuration=read(Path(final)/'configuration.json',{}) or {}
        tasks=configuration.get('tasks',{}).get('final',[])
        for run in (Path(final)/'final_test').glob('F*'):
            match=re.fullmatch(r'F(\d+)(?:-R\d+)?',run.name)
            record=read(run/'run.json',{}) or {}
            if not match or not record:continue
            index=int(match.group(1))-1;task=tasks[index] if index<len(tasks) else {}
            rows.append(('迁移',{'student_run':str(run),'task_id':task.get('id'),
                'reference_image':record.get('reference_source'),'status':record.get('status'),
                'evaluation_directory':str(run.parent/(run.name+'-evaluation')),'errors':[]}))
    unique={}
    for stage,job in rows:
        key=job.get('student_run')
        if key:unique.setdefault(key,(stage,job))
    return list(unique.values())


def split_costs(budget,student_paths):
    grouped=defaultdict(lambda:{'calls':0,'tokens':0,'unknown':0,'sessions':0})
    for row in budget.get('sessions',[]):
        source=row.get('source','');condition=row.get('condition','unknown')
        if source in student_paths:kind='Student 在线执行'
        elif condition in ('B','U','H'):kind='学习、评价及审计'
        else:kind='接口与模型预检'
        item=grouped[(condition,kind)];item['sessions']+=1;item['calls']+=row.get('calls',0)
        item['tokens']+=row.get('reported_tokens') or 0;item['unknown']+=row.get('requests_without_usage',0)
    return grouped


def create(plan_file,output=None):
    plan_file=Path(plan_file).resolve();plan=read(plan_file)
    if not plan:raise ValueError('Pilot plan is missing or unreadable')
    state=read(plan['state_file'],{}) or {}
    output=Path(output).resolve() if output else Path(plan['state_file']).resolve().parent.parent/'report'
    # Reports contain private visual artifacts and must never be written into Git.
    existing=output
    while not existing.exists():existing=existing.parent
    repository=subprocess.run(['git','-C',str(existing),'rev-parse','--show-toplevel'],capture_output=True,text=True)
    if repository.returncode==0:
        raise ValueError('Write the private report outside a Git checkout')
    output.mkdir(parents=True,exist_ok=True);assets=output/'assets';assets.mkdir(exist_ok=True)
    studies={}
    for condition in ('B','U','H'):
        directory=Path(plan['studies'][condition]);record=read(directory/'study.json',{}) or {}
        record['_directory']=str(directory);studies[condition]=record
    allow_final=state.get('status')=='frozen' and all((Path(plan['studies'][c])/'frozen_version.json').is_file() for c in ('B','U','H'))
    heldout_ids={str(task.get('id')) for task in plan.get('migration_tasks',[])}
    heldout_paths={str(Path(task['reference_image'])) for task in plan.get('migration_tasks',[]) if task.get('reference_image')}
    jobs=[]
    for condition,study in studies.items():
        for stage,job in study_jobs(study,allow_final):
            if not allow_final and (str(job.get('task_id')) in heldout_ids or str(job.get('reference_image')) in heldout_paths):
                continue
            jobs.append({'condition':condition,'stage':stage,'job':job})
    student_paths={row['job']['student_run'] for row in jobs}
    ledger=Path(plan['global_budget'])
    budget=GlobalBudget(ledger).observe() if ledger.is_file() else {}
    costs=split_costs(budget,student_paths)
    now=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    lines=['# Scene RSI 人类对齐两轮小实验：实际进度与证据','',
           f'生成时间：{now}。当前阶段：{label(state.get("status"))}；已完成阶段：{label(state.get("completed"))}。',
           '评价知识 J* 的人类一致性仍为 provisional；工程验收不代表审美对齐或泛化已验证。',
           '本报告只使用已经产生的实际文件。未完成、失败、缺失或未经验证均不推断为成功。','',
           '## 真实运行情况','']
    if state.get('error'):lines+=['调度停止或失败记录：`'+json.dumps(state['error'],ensure_ascii=False)+'`','']
    if not jobs:lines+=['目前没有可展示的实际 Student 结果。','']
    for condition in ('B','U','H'):
        study=studies[condition];lines+=['### '+condition+' 组','',
            '状态：'+label(study.get('status'))+'；当前版本：'+label(study.get('current_library'))+'。']
        if study.get('error'):lines+=['停止或失败：`'+json.dumps(study['error'],ensure_ascii=False)+'`']
        if not study.get('rounds'):lines+=['学习轮次：尚无记录。']
        for rnd in study.get('rounds',[]):
            lines+=['','第 '+label(rnd.get('round'))+' 轮：'+label(rnd.get('status'))+'；选择：`'+json.dumps(rnd.get('selection'),ensure_ascii=False)+'`。']
            if rnd.get('error'):lines+=['轮次异常：`'+json.dumps(rnd['error'],ensure_ascii=False)+'`']
            for teacher in rnd.get('teacher_plans',[]):
                result=teacher.get('output') or {}
                lines+=['教师决策：'+label(result.get('decision'))+'；原因（模型原文）：'+label(result.get('reason'))+'。',
                        link(teacher.get('record',''), '教师实际记录')]
            for candidate in rnd.get('candidates',[]):
                lines+=['候选 '+label(candidate.get('index'))+'：'+label(candidate.get('status'))+'；选择：`'+json.dumps(candidate.get('selection'),ensure_ascii=False)+'`。']
                for name,title in [('record','Acquisition 记录'),('functional_record','独立功能验证'),
                                   ('reviewed_functional_record','独立语义复核'),('comparison','选择集配对')]:
                    if candidate.get(name):lines+=[link(candidate[name],title)]
        for row in (r for r in jobs if r['condition']==condition):
            job=row['job'];run=Path(job['student_run']);result=read(run/'result.json',{}) or {}
            evaluation=Path(job.get('evaluation_directory') or run/'missing-evaluation');feedback=read(evaluation/'feedback.json',{}) or {}
            review=feedback.get('human_review') or {};human=review.get('result') or {}
            lines+=['',f"{row['stage']}任务 {label(job.get('task_id'))}：任务状态 {label(job.get('status'))}；SDK 状态 {label(result.get('sdk_status'))}；交付状态 {label((result.get('delivery') or {}).get('status'))}；评价状态 {label(review.get('status'))}。"]
            if job.get('errors'):lines+=['实际错误：`'+json.dumps(job['errors'],ensure_ascii=False)+'`']
            if result.get('execution_error'):lines+=['执行异常：`'+json.dumps(result['execution_error'],ensure_ascii=False)+'`']
            for defect in human.get('main_defects',[]):
                lines+=['评价问题（模型原文，非人类标注）：'+label(defect.get('problem'))+'；证据：'+label(defect.get('evidence_ids'))+'。']
            lines+=['；'.join([link(run/'workspace/final.png','实际渲染'),link(run/'workspace/scene.blend','场景'),
                           link(run/'workspace/build.py','源码'),link(run/'capture/trajs.json','轨迹'),link(evaluation/'feedback.json','实际评价')])]
        lines+=['']
    lines+=['## 成本','',
            '统计分开列出 Student 会话与学习、评价及审计会话；输入与输出 token 相加，缓存和推理子项不重复计算。美元费用未知。',
            '| 条件 | 类型 | 会话 | 已记录请求 | 已报告 token | 请求缺 usage |','|---|---|---:|---:|---:|---:|']
    for (condition,kind),v in sorted(costs.items()):
        lines+=[f"| {condition} | {kind} | {v['sessions']} | {v['calls']} | {v['tokens']} | {v['unknown']} |"]
    if not costs:lines+=['| 未知 | 暂无账本记录 | 0 | 未知 | 未知 | 未知 |']
    lines+=['',f"总账：确认请求 {label(budget.get('calls'))}；已报告 token {label(budget.get('reported_tokens'))}；"
            f"额外可能重连 {label(budget.get('possible_additional_attempts'))}；缺 usage {label(budget.get('requests_without_usage'))}。",
            '费用数值是已报告下限；在途或未报告的调用与美元账单未知。','',
            '## 留出迁移及人工审核','']
    if not allow_final:lines+=['三组版本尚未全部冻结；T1/T2 内容没有被本报告生成器读取，也尚未展示迁移结果。']
    else:lines+=['三组版本已冻结；仅展示实际已经执行并保存的迁移结果。未完成任务保持未知。']
    lines+=['[匿名图片审核页面](comparison.html)。未收到真实人工评分时，人工评分与人类偏好均为待审核。',
            '展示案例不代表总体结果；缺失和失败均在上方保留。']
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')

    key_path=output/'review_key.json';key=read(key_path,{}) or {}
    pending=[row for row in jobs if row['job']['student_run'] not in key]
    random.SystemRandom().shuffle(pending)
    for row in pending:
        job=row['job'];key[job['student_run']]={'alias':'S'+str(len(key)+1).zfill(4),'condition':row['condition'],'stage':row['stage']}
    save(key_path,key)
    sections=defaultdict(list)
    for row in jobs:
        job=row['job'];alias=key[job['student_run']]['alias'];task=label(job.get('task_id'))
        image=Path(job['student_run'])/'workspace/final.png'
        reference=Path(job['reference_image']) if job.get('reference_image') else Path(job['student_run'])/'inputs/reference.png'
        entry={'alias':alias,'status':label(job.get('status')),'image':None,'reference':None}
        for name,path in [('image',image),('reference',reference)]:
            if path.is_file():
                target=assets/(alias+'-'+name+path.suffix.lower());shutil.copy2(path,target)
                entry[name]='assets/'+target.name
        sections[(row['stage'],task)].append(entry)
    page=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>匿名场景审核</title>',
          '<style>body{font:16px sans-serif;margin:2rem} .grid{display:flex;gap:1rem;flex-wrap:wrap} '
          'figure{margin:0;max-width:360px}img{max-width:100%}textarea{width:100%;min-height:4em}</style>',
          '<h1>匿名场景审核</h1><p>图像来自实际运行。空白、失败和未完成不代表无缺陷；这里没有自动生成的人类评分。</p>']
    if not allow_final:page+=['<p>留出迁移尚未开放，不展示其图像。</p>']
    if not sections:page+=['<p>目前没有已保存的 Student 图片。</p>']
    for (stage,task),entries in sorted(sections.items()):
        page+=['<h2>'+html.escape(stage+'任务 '+task)+'</h2><div class="grid">']
        ref=next((e['reference'] for e in entries if e['reference']),None)
        if ref:page+=['<figure><figcaption>参考图</figcaption><a href="'+html.escape(ref)+'"><img src="'+html.escape(ref)+'" alt="参考图"></a></figure>']
        for entry in sorted(entries,key=lambda e:e['alias']):
            alias=html.escape(entry['alias']);status=html.escape(entry['status'])
            picture=('<a href="'+html.escape(entry['image'])+'"><img src="'+html.escape(entry['image'])+'" alt="'+alias+'"></a>' if entry['image'] else '<p>未产生渲染</p>')
            page+=['<figure data-sample="'+alias+'" data-task="'+html.escape(task,quote=True)+'"><figcaption>匿名样本 '+alias+'（'+status+'）</figcaption>'+picture+
                   '<label>人工恢复度评分 <select><option value="">未评分</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></label>'+
                   '<label>人工观察<textarea placeholder="填写可见缺陷、优点及改进优先级"></textarea></label></figure>']
        page+=['</div>']
    page+=['<p>页面不会自动提交、保存或推断评分；点击按钮将人工填写的内容下载到本地。</p>',
           '<button onclick="downloadReview()">下载人工审核 JSON</button>',
           '<script>function downloadReview(){let a=[...document.querySelectorAll(\'figure[data-sample]\')].map(x=>({sample:x.dataset.sample,task:x.dataset.task,rating:x.querySelector(\'select\').value||null,observation:x.querySelector(\'textarea\').value}));let b=new Blob([JSON.stringify(a,null,2)],{type:\'application/json\'}),u=URL.createObjectURL(b),p=document.createElement(\'a\');p.href=u;p.download=\'human-review.json\';p.click();URL.revokeObjectURL(u)}</script></html>']
    (output/'comparison.html').write_text('\n'.join(page))
    return {'report':str(output/'REPORT.md'),'comparison':str(output/'comparison.html'),
            'private_mapping':str(key_path),'samples':len(jobs),'heldout_opened':allow_final}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--plan',required=True);parser.add_argument('--output')
    args=parser.parse_args();print(json.dumps(create(args.plan,args.output),ensure_ascii=False))


if __name__=='__main__':main()
