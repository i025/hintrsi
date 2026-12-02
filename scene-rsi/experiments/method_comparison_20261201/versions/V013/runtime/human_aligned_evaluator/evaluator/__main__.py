import argparse
import json
from . import evaluate

def main():
    p=argparse.ArgumentParser(description='Fixed single-Student Human-Aligned Evaluator');p.add_argument('--reference-image',required=True);p.add_argument('--student-blend',required=True)
    p.add_argument('--capability-library',required=True);p.add_argument('--output-dir',required=True);p.add_argument('--config');p.add_argument('--student-render')
    a=p.parse_args();value=evaluate(a.reference_image,a.student_blend,a.capability_library,a.output_dir,a.config,a.student_render)
    print(json.dumps({'evaluation_id':value['evaluation_id'],'status':value['status'],'pipeline_enabled':False}))
    raise SystemExit(0 if value['status']=='complete' else 2)

if __name__=='__main__':main()
