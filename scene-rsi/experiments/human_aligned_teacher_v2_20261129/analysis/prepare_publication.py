"""Explicit public allowlist; original human feedback and full private traces stay local."""
import json
import re
from pathlib import Path
import shutil
from reviews import ROOT,OLD,read,write

def aggregate(value):
    if isinstance(value,dict):return {k:aggregate(v) for k,v in value.items() if k not in ['cases','source','directory','human','prediction']}
    if isinstance(value,list):return [aggregate(x) for x in value]
    return value

def main():
    assert (ROOT/'研究报告.md').exists() and (ROOT/'human_review_batch_03_blind.zip').exists()
    target=ROOT/'publication/scene-rsi/experiments/human_aligned_teacher_v2_20261129'
    assert not target.exists(),'Review and update only this study prefix if a publication draft already exists.'
    target.mkdir(parents=True)
    for folder in ['analysis','runtime_source']:
        for file in (ROOT/folder).rglob('*'):
            if not file.is_file() or '__pycache__' in file.parts:continue
            if file.suffix not in ['.py','.html'] and not (folder=='runtime_source' and file.name=='codex_model_catalog.json'):continue
            if folder=='analysis' and file.parent!=ROOT/'analysis':continue
            out=target/file.relative_to(ROOT);out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,out)
    for file in (ROOT/'interfaces').glob('*.md'):
        out=target/'interfaces'/file.name;out.parent.mkdir(exist_ok=True);shutil.copyfile(file,out)
    for condition in ['A_R1','B_R1','C_R1','R2','FINAL_V2']:
        source=ROOT/'teachers'/condition
        if not source.exists():continue
        destination=target/'teachers'/condition;shutil.copytree(source,destination,ignore=shutil.ignore_patterns('candidate.json'))
        config=read(ROOT/'configs/candidates'/(condition+'.json'),{})
        portable={k:v for k,v in config.items() if k in ['condition','retained_from','entrypoint_words','executable_files','artifact_present','audit_issues','frozen_at_utc','root_changed_operational_content','independent_answers_used']}
        portable.update(instruction_path='teachers/'+condition+'/teacher.md',artifact_directory='teachers/'+condition,
                        proposal={'decision':config.get('proposal',{}).get('decision','frozen_retained')})
        write(target/'configs/candidates'/(condition+'.json'),portable)
    for name in ['T2_V1.md','T3_V1.md']:
        shutil.copyfile(OLD/'knowledge'/name,target/'teachers'/name)
    (target/'prompts').mkdir(exist_ok=True)
    for name in ['teacher_learner.txt','semantic_comparison.txt']:
        text=(ROOT/'prompts'/name).read_text()
        if name=='teacher_learner.txt':text=re.sub(r'The original P\d+ [^.]+?data, not an error to correct\.','Preserve structured-versus-text differences as data, not errors to correct.',text)
        (target/'prompts'/name).write_text(text)
    for name in ['selection_protocol.json','final_teacher_freeze.json','resource_environment.json','blind_supplement_protocol.json']:
        write(target/'configs'/name,read(ROOT/'configs'/name))
    for name in ['final_development_metrics.json','final_independent_metrics.json','cost_totals.json','label_field_availability.json']:
        write(target/'results'/name,aggregate(read(ROOT/'analysis'/name)))
    rounds=[]
    for number in [1,2,3]:
        value=read(ROOT/'analysis/selection'/('round_'+str(number)+'.json'))
        rounds.append({'round':number,'parent':value['parent'],'parent_vector':value['parent_vector'],'retained':value['retained'],'reason':value['reason'],
            'candidates':[{'condition':x['condition'],'vector':x['vector'],'eligible':x['eligible'],'artifact_valid':x['artifact_valid']} for x in value['candidates']],
            'visible_recommendation':value.get('visible_recommendation'),'formal_proposal_saved':value.get('formal_proposal_saved')})
    write(target/'results/rounds.json',rounds)
    write(target/'results/runtime_origin.json',{'base_commit':'10b69293c4bc7988dfdb1a10f287587024780044','reused_files':18,'unchanged_files':17,
        'modified_reused_file':'runtime_source/harness/isolation.py','change':'Optional bootstrap image filename; SDK and Bridge unchanged.'})
    shutil.copyfile(ROOT/'公开研究报告.md',target/'研究报告.md')
    (target/'README.md').write_text('''# Human-Aligned Teacher V2

独立研究分支中的实际人类反馈教师研究。结果、失败轮、模型用量与限制见 [中文报告](研究报告.md)。全部Teacher/Learner/Student/辅助模型使用原 Claude Agent SDK → Codex CLI Bridge → gpt-6.1-terra / low。

本目录只公开通用源码、模板、可迁移教师工作流、冻结协议与脱敏汇总。原始人工反馈、具体逐例答案、来源映射、完整私人轨迹、真实Student场景/图像和人工盲评包保留本地，不包含在公开提交中。公开结果不含逐例标签；完整逐尝试表和实际命令在本地归档。

实际运行源码保留原工程风格和现有环境路径。公开配置的产物路径改为相对于本目录；复现实验需要授权的本地V1归档与人工数据。公开teacher_learner模板仅移除一条与私有标注绑定的具体ID/答案提示；本地实际提示及其真实模型请求完整保留。模板不冒充逐字公开全部私有输入。

R1保留来源A；R2真实实验后验证退化被拒绝；R3执行技术调查后未保存规定交付文件，没有伪造新候选。FINAL_V2是实际保留的A，不能当作另一个新算法。第三批人工反馈未收到，不能宣称Student改善已得到人类验证。

原8次Student全部保留。一次带条件标签的检查图造成原办公室结果曝光，额外预先固定另一真实办公室起点并作四条件补充，仅为形成未展示条件身份的新盲评材料，不按质量挑图；全部额外成本计入。未更改共享RSI控制器或原独立候选晋升标准。
''')
    (target/'.gitignore').write_text('private/\ndata/\nruns/\nlearning/\npilot/\nlogs/\n*.blend\n*.zip\n__pycache__/\n')
    # Exact free-text leakage check; no hashes, signatures or raw answers written publicly.
    originals=[read(ROOT/'data/originals/batch01.json'),read(ROOT/'data/originals/batch02.json')]
    reasons=set()
    for original in originals:
        for annotation in original.get('annotations',{}).values():
            for item in [annotation,annotation.get('blind_stage',{})]:
                reason=item.get('reason')
                if isinstance(reason,str) and len(reason)>=4:reasons.add(reason)
    leaks=[]
    for file in target.rglob('*'):
        if not file.is_file():continue
        text=file.read_text()
        if any(reason in text for reason in reasons):leaks.append(str(file.relative_to(target)))
    write(ROOT/'private/publication_review.json',{'public_root':str(target),'file_count':sum(p.is_file() for p in target.rglob('*')),
        'raw_human_reason_matches':leaks,'raw_exports_included':False,'private_provenance_included':False,'auth_or_full_trajectories_included':False,
        'template_private_specific_sentence_redacted':True})
    assert not leaks,'Keep draft local and remove any actual private feedback before publication.'
    print('Public allowlist prepared; files',sum(p.is_file() for p in target.rglob('*')),'exact raw human reason leaks',len(leaks))

if __name__=='__main__':main()
