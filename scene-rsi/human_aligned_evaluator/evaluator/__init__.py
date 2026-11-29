"""Fixed human-aligned evaluator; no scene editing or library evolution."""
__version__='0.1.0'

def evaluate(reference_image,student_blend,capability_library,output_dir,config=None,optional_student_render=None):
    from .runner import evaluate as run
    return run(reference_image,student_blend,capability_library,output_dir,config,optional_student_render)
