"""Opt-in live acceptance check. Uses configured search/model services and quota."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
from research_agent.core import Agent, Source
from research_agent.tools import LLM, WebSearch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--follow-up-only', action='store_true', help='Reuse the public-web check report in tmp/live-check.json.')
    args = parser.parse_args()
    load_dotenv(ROOT / '.env')
    agent = Agent(LLM(), WebSearch(), emit=lambda e: print(e['stage'] + ': ' + e['detail'], flush=True))
    try:
        cache = ROOT / 'tmp/live-check.json'
        if args.follow_up_only:
            if not cache.exists():
                raise ValueError('Run the full check first to create tmp/live-check.json.')
            result = json.loads(cache.read_text(encoding='utf-8'))
        else:
            result = agent.run('What are the benefits and limitations of retrieval-augmented generation?', max_queries=1, max_sources=3)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        answer = agent.answer('What is one limitation supported by these sources?', [Source(**s) for s in result['sources']], topic=result['topic'], report=result['report'])
        print(f"PASS: live report with {len(result['sources'])} sources; follow-up answer length {len(answer)} characters.")
        return 0
    except ValueError as exc:
        print('Live check failed: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
