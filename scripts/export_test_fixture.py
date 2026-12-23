"""Offline test helper: generate a real API report and export with a table fixture.

Used only by Playwright; creates a temporary database and never contacts providers.
"""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from backend.main import create_app
from research_agent.core import REPORT_HEADINGS
from research_agent.tools import DemoLLM


class FixtureSearch:
    def search(self, query):
        return [
            {'title': 'Controlled study A', 'url': 'https://evidence.example/study_a_',
             'raw_content': 'Study A found a benefit in this synthetic fixture; generalization remains uncertain.'},
            {'title': 'Controlled study B', 'url': 'https://evidence.example/' + 'long_study_path-' * 15,
             'raw_content': 'Study B found a conflicting result in this synthetic fixture; evidence is limited.'},
        ]


class TableLLM(DemoLLM):
    def complete(self, system, prompt):
        if prompt.startswith(('REPORT:', 'REWRITE THE COMPLETE RESEARCH REPORT.')):
            bodies = [
                'OFFLINE TEST FIXTURE — contradictory synthetic findings, not live research. [S1] [S2]',
                'Two registered fixture sources were analyzed and compared. [S1] [S2]',
                '| Source | Observation | Limitation |\n| --- | --- | --- |\n'
                '| [S1] | Benefit in a controlled fixture | Generalization uncertain |\n'
                '| [S2] | Conflicting result in a controlled fixture | Limited evidence |',
                'The two findings disagree. The fixtures do not establish a general conclusion. [S1] [S2]',
                'Synthetic evidence cannot support real scientific or clinical claims. [S1] [S2]',
                'Review original evidence before drawing conclusions. [S1] [S2]',
            ]
            return '\n\n'.join('## ' + heading + '\n' + body for heading, body in zip(REPORT_HEADINGS, bodies))
        return super().complete(system, prompt)


def main():
    with TemporaryDirectory() as directory, patch('backend.agents.factory.providers', lambda *args: (TableLLM(), FixtureSearch())):
        with TestClient(create_app(Path(directory) / 'fixture.db')) as client:
            sid = client.post('/api/sessions', json={'mode': 'demo'}).json()['id']
            response = client.post('/api/research', json={'session_id': sid, 'topic': 'Fixture evidence comparison', 'depth': 'comprehensive'})
            assert response.status_code == 202
            for _ in range(100):
                data = client.get('/api/research/' + sid).json()
                if data['status'] in ('completed', 'failed'):
                    break
                time.sleep(.02)
            assert data['status'] == 'completed', data.get('error')
            exported = client.get(f'/api/research/{sid}/report')
            assert exported.status_code == 200 and exported.text == data['result']['report']
            assert client.get(f'/api/research/{sid}/report?format=json').json()['result'] == data['result']
            print(json.dumps(data))


if __name__ == '__main__':
    main()
