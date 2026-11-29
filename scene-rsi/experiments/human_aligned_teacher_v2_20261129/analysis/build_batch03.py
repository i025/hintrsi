"""Package actual pilot outputs anonymously; human response fields start empty."""
from itertools import combinations
import argparse
import random
import shutil
import zipfile
from reviews import ROOT,read,write

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--manifest',default=str(ROOT/'configs/pilot_initial_states.json'));parser.add_argument('--output',default='human_review_batch_03');args=parser.parse_args()
    out=ROOT/args.output
    if out.exists() and not any(out.iterdir()):out.rmdir()
    assert not out.exists(),'Preserve generated blind package.'
    out.mkdir();cases=[];private=[];rng=random.Random(291130)
    for row in read(args.manifest):
        pairs=list(combinations(['S0','S1','S2','S3'],2));rng.shuffle(pairs)
        for pair in pairs:
            order=list(pair);rng.shuffle(order);ident='H'+str(len(cases)+1).zfill(3);folder=out/'assets'/ident;folder.mkdir(parents=True)
            images={};sources={}
            for source,name in [(row['reference'],'reference.png'),(row['render'],'initial.png')]:
                shutil.copyfile(source,folder/name);images[name.removesuffix('.png')]=f'assets/{ident}/{name}'
            unavailable=[]
            for side,condition in zip(['A','B'],order):
                run=ROOT/'pilot/students'/f'pilot-student-{row["id"]}-{condition}';render=run/'workspace/final.png'
                unified=ROOT/'pilot/assessment'/row['id']/condition/'unified.png'
                if render.exists():shutil.copyfile(render,folder/(side+'.png'));images[side]=f'assets/{ident}/{side}.png'
                else:images[side]=None;unavailable.append(side+' actual final render unavailable')
                if unified.exists():shutil.copyfile(unified,folder/(side+'-unified.png'));images[side+'_unified']=f'assets/{ident}/{side}-unified.png'
                else:images[side+'_unified']=None;unavailable.append(side+' assessment view unavailable')
                # Up to two actual earlier captured renders; exclude starting reference/initial copies.
                captures=[]
                for capture in sorted((run/'capture').glob('blender_*')):
                    files=[x for x in (capture/'artifacts').rglob('*.png') if x.name not in ['reference.png','initial.png']]
                    if files:captures.append((capture,files[0]))
                images[side+'_intermediate']=[]
                for k,(capture,image) in enumerate(captures[:-1][:2],1):
                    name=f'{side}-state-{k}.png';shutil.copyfile(image,folder/name);images[side+'_intermediate'].append(f'assets/{ident}/{name}')
                sources[side]={'condition':condition,'run':str(run),'actual_render':str(render),'unified_render':str(unified),
                    'capture_states':[str(x[0]) for x in captures]}
            cases.append({'id':ident,'objective':'fidelity','images':images,'unavailable':unavailable,
                'view_note':'统一视角由评价端对实际停止时保留的场景渲染，包括可能未修改的状态，并非学生交付图。使用同一初始相机；坐标或尺度改变会影响可比性。实际交付视角仅显示 Student 确实生成的画面。'})
            private.append({'id':ident,'initial_state':row,'sides':sources,'human_annotations':None})
    mapping_name='batch03_blind_source_mapping.json' if args.output.endswith('_blind') else 'batch03_source_mapping.json'
    write(out/'cases.json',cases);write(ROOT/'private'/mapping_name,private)
    template=(ROOT/'analysis/batch03_template.html').read_text()
    if args.output.endswith('_blind'):
        template=template.replace('scene-human-review-batch03-20261129-v2','scene-human-review-batch03-blind-20261129-v2').replace('real-student-corrections-20261129-v2','real-student-corrections-blind-20261129-v2')
    (out/'index.html').write_text(template.replace('__CASES__',__import__('json').dumps(cases,ensure_ascii=False)))
    (out/'使用说明.txt').write_text('离线打开 index.html。所有答案初始为空；浏览器自动保存，建议随时导出 JSON。\n只比较可见缺陷及改进，不要求 Blender 技术方案。统一视角是额外评估渲染，不替代 Student 的真实最终视角。\n本批不包含机器评分或教师条件，不要求填写已在理由中说明的重复字段。\n')
    with zipfile.ZipFile(ROOT/(args.output+'.zip'),'w',zipfile.ZIP_DEFLATED) as archive:
        for file in out.rglob('*'):
            if file.is_file():archive.write(file,file.relative_to(ROOT))
    print('Built',len(cases),'actual anonymous comparisons; no human labels generated.')

if __name__=='__main__':main()
