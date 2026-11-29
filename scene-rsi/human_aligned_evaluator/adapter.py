"""Disabled-by-default adapter for an ended Student job; no pipeline wiring."""
from pathlib import Path


def _inputs(job):
    """Read only the current Student reference, scene, and optional render."""
    run = Path(job['student_run']).resolve()
    reference = next((p for p in (run / 'inputs/reference.png', run / 'workspace/reference.png')
                      if p.is_file()), None)
    if reference is None:
        raise FileNotFoundError('The Student run does not contain its saved reference image.')
    scene = run / 'workspace/scene.blend'
    if not scene.is_file():
        raise FileNotFoundError('The Student run does not contain a delivered scene.blend.')
    render = run / 'workspace/final.png'
    return reference, scene, render if render.is_file() else None


def _evaluate(job, capability_library, output_dir, config, evaluator=None):
    reference, scene, render = _inputs(job)
    if evaluator is None:
        from .evaluator import evaluate
        evaluator = evaluate
    feedback = evaluator(reference_image=reference, student_blend=scene,
                         capability_library=Path(capability_library), output_dir=Path(output_dir),
                         config=config.get('evaluator', {}), optional_student_render=render)
    return {'run_id': job.get('job_id'), 'feedback': feedback}


def evaluate_job(job, capability_library, output_dir, config=None, *, evaluator=None):
    """Future opt-in call. Disabled unless the caller explicitly enables it."""
    config = config or {}
    if config.get('integration', {}).get('enabled') is not True:
        return {'run_id': job.get('job_id'), 'status': 'disabled', 'feedback': None}
    return _evaluate(job, capability_library, output_dir, config, evaluator)


def replay(job, capability_library, output_dir, config=None, *, evaluator=None):
    """Explicit offline compatibility check; does not enable or alter a pipeline."""
    return _evaluate(job, capability_library, output_dir, config or {}, evaluator)
