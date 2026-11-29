"""Command-line entry point for one independent evaluation."""
import argparse
import json
from pathlib import Path
import sys
from .evaluator import evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', required=True)
    parser.add_argument('--student-blend', required=True)
    parser.add_argument('--capability-library', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--student-render')
    parser.add_argument('--config', help='JSON file with optional execution budget and evaluation ID')
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text()) if args.config else {}
    result = evaluate(args.reference, args.student_blend, args.capability_library,
                      args.output_dir, config, args.student_render)
    print(json.dumps({'status': result['status'], 'output_directory': str(Path(args.output_dir).resolve())}, ensure_ascii=False))
    return 0 if result['status'] == 'complete' else 1


if __name__ == '__main__':
    sys.exit(main())
