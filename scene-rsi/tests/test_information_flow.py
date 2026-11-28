"""Actual evidence-view checks using historical files; model decisions are engineering mocks."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'harness'), str(ROOT / 'analysis')]
from rsi_fixture import OfflineController, configuration, LABEL
import run_rsi as rsi
from rsi_evidence import read, trajectory_catalog
from run_capability_acquisition import write

HISTORY = ROOT / 'experiments/experiment_01_natural_trajectories/runs'
RUNS = [str(HISTORY / ('S01-R' + str(number))) for number in [1, 2]]
SAVED = ROOT / 'experiments/experiment_02_teacher_guided_exploration/runs/S01-E3-R1'
EVALUATION = ROOT / 'experiments/student_evaluation/stage_05_code_review/preflight/complete'
ACTUAL = Path(read(EVALUATION / 'feedback.json')['student']['run'])


def make_case(root, name, limit=None, extraction='multi_summary', source='trajectory', runs=None):
    config = configuration(root / name)
    config.update(trajectory_limit=limit, use_history=False, initial_library=None, without_library=True,
                  evidence=[], historical_runs=runs or RUNS, historical_evaluations={})
    config['limits'].update(rounds=1, natural_repeats=1)
    config['mechanisms'].update(experience='different_hints', extraction=extraction,
        alignment=extraction in ['aligned_summary', 'ctcd'], knowledge_source=source, gt=source != 'trajectory')
    if source != 'trajectory':
        config['development_gt']=[read(ROOT/'configs/scenes.json')['scenes'][0]['blend']]
        config['gt_roles']=['gt']
    source_file=root/(name+'-input.json')
    write(source_file,config)
    return source_file,config


def roles(directory):
    return [path.parent for path in directory.glob('rounds/**/input.json') if 'role' in read(path)]


def visible(role):
    return read(role/'inputs/evidence_index.json')['files']


def guest_file(role, source):
    row=next(row for row in visible(role) if row['source']==str(source))
    mount=next(item for item in read(role/'inputs/invocation.json')['session']['readonly_mounts']
               if row['path'].startswith(item['target']+'/'))
    return Path(mount['source'])/Path(row['path']).relative_to(mount['target'])


class InformationFlow(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory(prefix='rsi-information-flow-')
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)

    def test_validation_history_preserves_gt_provenance_and_requires_history(self):
        attempt = {'student_run': str(self.root / 'student'), 'evaluation_directory': str(self.root / 'evaluation')}
        comparison = self.root / 'comparison.json'
        write(comparison, {'pairs': [{'parent': {'attempt': attempt}, 'candidate': {'attempt': attempt}}]})
        index = self.root / 'experience.json'
        write(index, {'learning_sources': {'gt_sources': [str(self.root / 'private.blend')]},
                      'candidates': [{'comparison': str(comparison)}]})
        history = [{'index': str(index)}]
        self.assertEqual(rsi.history_validation_jobs(history, allow_gt=False), [])
        self.assertEqual(rsi.history_validation_jobs(history, allow_gt=True), [attempt, attempt])
        write(index, {'candidates': [{'comparison': str(comparison)}]})
        self.assertEqual(rsi.history_validation_jobs(history, allow_gt=True), [])

    def execute(self,name,limit=1,extraction='multi_summary',source='trajectory',extra=None,runs=None):
        source_file,config=make_case(self.root,name,limit,extraction,source,runs)
        if extra:
            extra(config)
            write(source_file,config)
        directory=rsi.prepare(source_file)
        controller=OfflineController(directory)
        controller.run()
        return controller

    def test_single_source_restricts_all_upstream_and_acquisition_readable_views(self):
        single=self.execute('single',1)
        multiple=self.execute('multiple',2)
        for controller,count in [(single,1),(multiple,2)]:
            for role in roles(controller.directory):
                config=read(role/'input.json')
                if config['role']=='functional_validation':continue
                files=visible(role)
                sources={row['source'] for row in files}
                for run in RUNS[:count]:
                    path=Path(run)/'capture/trajs.json'
                    self.assertIn(str(path),sources,(config['role'],count))
                    self.assertEqual(guest_file(role,path).read_bytes(),path.read_bytes())
                    saved=trajectory_catalog([run])[0]['existing_state_records']
                    for path in saved:
                        self.assertEqual(guest_file(role,path).read_bytes(),Path(path).read_bytes())
                if count==1:
                    self.assertFalse(any(str(Path(RUNS[1]))+'/' in value for value in sources),config['role'])
                self.assertEqual(config['source_scope']['trajectory_sources'],RUNS[:count])
                self.assertEqual(config['source_scope']['visible_evidence'],config['evidence'])
                # No broad root or sibling branch directory is mounted as a shortcut.
                self.assertNotIn(str(ROOT),config['evidence'])
                for row in files:
                    self.assertTrue(row['available'])
                    self.assertTrue(guest_file(role,row['source']).is_file())

    def test_derived_and_historical_evidence_must_have_matching_sources(self):
        allowed=self.root/'allowed-derived.json';other=self.root/'other-derived.json';gt=self.root/'gt-derived.json'
        for path in [allowed,other,gt]:write(path,{'kind':LABEL,'opaque_marker':path.stem})
        def configure(config):
            config['evidence']=[
                {'path':str(allowed),'trajectory_sources':[RUNS[0]],'gt_sources':[]},
                {'path':str(other),'trajectory_sources':[RUNS[1]],'gt_sources':[]},
                {'path':str(gt),'trajectory_sources':[],'gt_sources':[str(self.root/'GT.blend')]}]
        controller=self.execute('derived',extra=configure)
        for role in roles(controller.directory):
            if read(role/'input.json')['role']=='functional_validation':continue
            sources={row['source'] for row in visible(role)}
            self.assertIn(str(allowed),sources)
            self.assertNotIn(str(other),sources)
            self.assertNotIn(str(gt),sources)
            self.assertEqual(read(guest_file(role,allowed))['opaque_marker'],'allowed-derived')
        for modify in [lambda c:c.update(use_history=True),lambda c:c.update(evidence=[str(allowed)])]:
            path,config=make_case(self.root,'invalid-'+str(len(list(self.root.glob('invalid*')))),1)
            modify(config);write(path,config)
            with self.assertRaises(ValueError):rsi.prepare(path)

    def test_gt_origin_is_not_an_alternate_raw_gt_mount_and_history_keeps_origin(self):
        gt=read(ROOT/'configs/scenes.json')['scenes'][0]['blend']
        source,config=make_case(self.root,'direct-gt',1)
        config['evidence']=[{'path':gt,'trajectory_sources':[],'gt_sources':[gt]}]
        write(source,config)
        with self.assertRaises(ValueError):rsi.prepare(source)
        report=self.root/'prior-gt-report.json';write(report,{'kind':LABEL})
        index=self.root/'prior-index.json'
        write(index,{'learning_sources':{'trajectory_sources':[], 'gt_sources':[gt]},
            'modules':{'gt':str(report)}})
        self.assertEqual(rsi.history_evidence([{'index':str(index)}],False),[])
        self.assertIn(str(report),rsi.history_evidence([{'index':str(index)}],True,include_trajectories=False))


    def test_mechanism_conditions_share_identical_original_sources(self):
        matrices=[]
        for name in ['multi_summary','aligned_summary','ctcd','none']:
            controller=self.execute(name,2,name)
            row=controller.record['rounds'][0]
            acquisition=controller.directory/'rounds/R001/candidates/C01/acquisition'
            sources={item['source'] for item in visible(acquisition)}
            comparison = read(acquisition/'inputs/research.json').get('comparison_evidence')
            if name == 'ctcd':
                self.assertIn(comparison, sources)
                sources.remove(comparison)
            else:
                self.assertIsNone(comparison)
            matrices.append(sources)
            for run in RUNS:
                self.assertIn(str(Path(run)/'capture/trajs.json'),sources)
            self.assertEqual('ctcd' in row['modules'],name=='ctcd')
            self.assertEqual('alignment' in row['modules'],name in ['ctcd','aligned_summary'])
            if name=='none':
                self.assertNotIn('summary',row['modules'])
                self.assertIsNone(read(acquisition/'inputs/research.json')['knowledge'])
                self.assertEqual(read(acquisition/'research.json')['output']['decision'],'modify')
                self.assertIn('comparison', (acquisition/'session/inputs/prompt.txt').read_text())
        self.assertTrue(all(value==matrices[0] for value in matrices))

    def test_frozen_reference_and_actual_initial_checkpoint_are_readable(self):
        controller=self.execute('checkpoint',1,runs=[str(SAVED),RUNS[1]])
        catalog=read(controller.directory/'rounds/R001/source_selection.json')['catalog'][0]
        self.assertIsNotNone(catalog['initial_checkpoint'])
        checkpoint=Path(catalog['initial_checkpoint'])/'scene.blend'
        self.assertTrue(checkpoint.is_file())
        for role in roles(controller.directory):
            if read(role/'input.json')['role']=='functional_validation':continue
            for path in [Path(catalog['reference_image']),checkpoint,SAVED/'capture/trajs.json']:
                self.assertEqual(guest_file(role,path).read_bytes(),path.read_bytes())
        # A newly prepared run's immutable reference takes precedence over workspace/reference.
        run=self.root/'frozen-run';(run/'inputs').mkdir(parents=True);(run/'workspace').mkdir()
        actual_ref=Path(catalog['reference_image'])
        (run/'inputs/reference.png').write_bytes(actual_ref.read_bytes())
        (run/'workspace/reference.png').write_bytes(b'ENGINEERING DIFFERENT WORKSPACE IMAGE')
        self.assertEqual(trajectory_catalog([str(run)])[0]['reference_image'],str(run/'inputs/reference.png'))
        self.assertIn(str(run/'inputs/reference.png'),rsi.run_evidence(run))
        self.assertIsNone(trajectory_catalog([str(run)])[0]['initial_checkpoint'])

    def test_explicit_independent_evaluation_is_mounted_with_original_observations(self):
        self.assertEqual(read(EVALUATION/'feedback.json')['student']['run'],str(ACTUAL))
        def configure(config):config['historical_evaluations']={str(ACTUAL):[str(EVALUATION)]}
        controller=self.execute('evaluation',1,extra=configure,runs=[str(ACTUAL)])
        for role in roles(controller.directory):
            if read(role/'input.json')['role']=='functional_validation':continue
            for path in [EVALUATION/'feedback.json',EVALUATION/'technical.json',ACTUAL/'capture/trajs.json']:
                self.assertTrue(path.is_file())
                self.assertEqual(guest_file(role,path).read_bytes(),path.read_bytes())
            sources={row['source'] for row in visible(role)}
            self.assertFalse(any('/backend_home/' in path or path.endswith('/auth.json') for path in sources))

    def test_gt_only_history_never_mounts_student_implementations(self):
        controller=self.execute('gt',None,source='gt',extra=lambda c:(c.update(use_history=True),c['limits'].update(rounds=2)))
        for role in roles(controller.directory):
            config=read(role/'input.json')
            files=visible(role)
            if config['role']=='functional_validation':continue
            for row in files:
                self.assertFalse(row['source'].endswith('/workspace/build.py'))
                self.assertFalse('/capture/blender_' in row['source'])
                self.assertFalse(row['source'].endswith('/capture/trajs.json'))
                if row['scope']=='development_gt':self.assertEqual(config['role'],'gt')
        second=read(controller.directory/'rounds/R002/candidates/C01/acquisition/input.json')
        self.assertEqual(second['source_scope']['trajectory_sources'],[])
        self.assertTrue(second['source_scope']['history_records'])

    def test_full_analysis_is_not_implicitly_included_in_student_originals(self):
        run=self.root/'run';(run/'analysis').mkdir(parents=True)
        secret=run/'analysis/gt_projection_research.json';write(secret,{'kind':LABEL})
        self.assertNotIn(str(run/'analysis'),rsi.run_evidence(run))
        self.assertNotIn(str(secret),rsi.run_evidence(run))

    def test_unrecorded_initial_checkpoint_stays_unknown(self):
        row=trajectory_catalog([RUNS[0]])[0]
        self.assertIsNone(row['initial_checkpoint'])
        self.assertTrue(Path(row['retained_scene']).exists())
        self.assertEqual(row['checkpoint_kind'],'retained_student_state')
        missing=trajectory_catalog([str(self.root/'not-saved-run')])[0]
        self.assertIsNone(missing['sdk_trajectory'])
        self.assertEqual(missing['sdk_trajectory_status'],'not_saved')


if __name__=='__main__':unittest.main()
