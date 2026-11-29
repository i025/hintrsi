"""Publish only generic software, portable schema and aggregate research results."""
import shutil
from common import ROOT,read,write

def main():
    target=ROOT/'publication/scene-rsi/experiments/human_attention_alignment_20261130'
    assert not target.exists()
    target.mkdir(parents=True)
    sources=['common.py','build_analysis.py','summarize_attention.py','build_review.py','review_template.html','check_review.py','audit_camera_targets.py','check_artifacts.py','prepare_publication.py']
    for name in sources:
        out=target/'analysis'/name;out.parent.mkdir(exist_ok=True);shutil.copyfile(ROOT/'analysis'/name,out)
    (target/'analysis/curation.example.py').write_text('''"""Schema-only example; actual private researcher curation is not published."""
DEFECTS={}
PROGRESS={}
INFERENCE={}
TOLERANCE={}
ALIASES={}
SIDES={}
TYPES={}
CROSS={}
EXPECTED={}
FLAGS={}
''')
    for name in ['coverage.json','provisional_attention_summary.json','provisional_recall_at_k.json','camera_attention_summary.json','researcher_camera_target_summary.json','browser_checks.json','artifact_checks.json','report_scope.json']:
        value=read(ROOT/'results'/name)
        if name=='provisional_attention_summary.json':
            scenes=sorted({r['group'] for r in value if r['dimension']=='scene'})
            masked={scene:'SourceScene'+str(i+1).zfill(2) for i,scene in enumerate(scenes)}
            value=[dict(r,group=masked[r['group']]) if r['dimension']=='scene' else r for r in value]
        write(target/'results'/name,value)
    priorities=read(ROOT/'results/priority_alignment_availability.json')
    write(target/'results/priority_alignment_availability.json',{k:v for k,v in priorities.items() if k!='units'})
    shutil.copyfile(ROOT/'公开专项报告.md',target/'专项报告.md')
    (target/'README.md').write_text('''# Human Attention Alignment

回顾性研究，基于V1 `10b69293c4bc7988dfdb1a10f287587024780044` 与V2 `2cd0ff0d464c79c8f8acd57be6da7fb312024905`。本轮新增实验模型调用0、Blender执行0，未改冻结教师、历史实验或公共RSI控制器。

见[脱敏中文报告](专项报告.md)。公开范围仅通用分析/离线页面源码、汇总统计和方法。原始人工反馈、逐例缺陷、原始教师输出、完整私人轨迹、图片/场景、来源映射、实际复核页面及其条件映射均保留本地。这里没有第三批Student盲评标签或映射。

`analysis/curation.example.py` 仅展示私有研究者分类的数据接口，不是假装实际人工或语义标签。实际私有curation、相机逐条判断和含原文的报告生成器未公开；执行需要获授权的本地V1/V2档案。公开源场景分组使用匿名SourceScene编号，真实场景对应表未提交。

主要输出Human Defect Units区分current_defect/progress/hidden inference/tolerance等；Teacher Defect Units保留实际JSON字段；矩阵区分full/partial/missed/contradictory/uncertain/missing_output。已有模型建议没有升级为人工真值，Top-K平局不按原文顺序打破，没有部分匹配加权总分、严格Precision或补造Priority Alignment。

历史独立场景现在属于回顾性分析，不能再作为下一代教师的新留出。匿名关注点复核任务与第三批Student质量盲评分开；人工答案尚未返回。
''')
    (target/'.gitignore').write_text('private/\ndata/\nhuman_attention_review/\n*.zip\n*.blend\n__pycache__/\n')
    reasons=[]
    for name in ['batch01.json','batch02.json']:
        for h in read(ROOT/'data/originals'/name)['annotations'].values():
            for x in [h,h.get('blind_stage',{})]:
                if len(x.get('reason',''))>=4:reasons.append(x['reason'])
    leaks=[]
    for p in target.rglob('*'):
        if p.is_file() and any(reason in p.read_text() for reason in reasons):leaks.append(str(p.relative_to(target)))
    review={'public_file_count':sum(p.is_file() for p in target.rglob('*')),'exact_human_reason_leaks':leaks,
            'private_exports_or_mapping_included':False,'raw_teacher_outputs_included':False,'actual_images_included':False,'source_scene_groups_anonymized':True}
    write(ROOT/'private/publication_review.json',review);assert not leaks
    print('Prepared public allowlist:',review)

if __name__=='__main__':main()
