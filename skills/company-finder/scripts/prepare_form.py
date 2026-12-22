"""Create a chat-owned form instance and print its renderer JSON. Standard library only."""
import argparse
import json
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ASSET = SKILL / 'assets' / 'questionnaire.html'
MARKER = '<script id="bto-prospect-initial" type="application/json">{}</script>'


def prepare(output, answers=None):
    output = Path(output).resolve()
    package = SKILL.parents[1]
    if output.is_relative_to(package):
        raise ValueError('Write private form instances outside the plugin checkout/cache.')
    if answers is None:
        answers = {}
    if not isinstance(answers, dict):
        raise ValueError('Answers must be a JSON object.')
    data = dict(answers, kind='bto_prospecting_brief')
    encoded = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    source = ASSET.read_text(encoding='utf-8')
    if source.count(MARKER) != 1:
        raise ValueError('The form must contain one empty prefill marker.')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(source.replace(MARKER, MARKER.replace('{}', encoded)), encoding='utf-8')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--answers', type=Path, help='Private JSON object containing already-known answers')
    parser.add_argument('--output', type=Path, required=True, help='Private output path outside the plugin')
    args = parser.parse_args()
    answers = json.loads(args.answers.read_text(encoding='utf-8')) if args.answers else None
    output = prepare(args.output, answers)
    print(json.dumps({'path': output.as_posix()}, ensure_ascii=True))


if __name__ == '__main__':
    main()
