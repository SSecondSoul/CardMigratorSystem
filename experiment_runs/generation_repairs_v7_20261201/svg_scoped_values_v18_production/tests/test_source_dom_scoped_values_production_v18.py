"""Source-owned SVG event repair through the bundled engine and real dispatch."""
import json
import subprocess
import unittest
from hashlib import sha256
from unittest.mock import patch
import test_source_dom_scoped_values_staging_v18 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal


def production_propose(source, code, ssm=None):
    result = subprocess.run(
        ['node', str(PROJECT/'engine/migration_pipeline/utils/source_dom_semantics.cjs')],
        input=json.dumps(dict(vue=source, code=code, ssm=ssm or {}, repair=True)),
        text=True, encoding='utf-8', capture_output=True, check=True, timeout=40)
    return json.loads(result.stdout)


class ProductionScopedEventControls(controls.ScopedNativeValueStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.proposal = patch.object(controls, 'propose', production_propose)
        cls.proposal.start()

    @classmethod
    def tearDownClass(cls):
        cls.proposal.stop()


class ProductionScopedEventDispatch(unittest.TestCase):
    def test_normalizer_repairs_and_validator_rechecks_callable_svg_events(self):
        settings=load_settings(project_root=PROJECT, environ={})
        source, target = controls.SOURCE, controls.TARGET
        ssm=SSMExtractor(settings.repository_root).extract(
            source.encode(), 'Plot.vue', sha256(source.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root, 'validate', source=source, code=target, ssm=ssm)
        self.assertIn('invalid_san_inline_event_assignment', {x['code'] for x in before['validation_errors']})
        result=normalize_proposal(settings, legacy_stage, BrowserEvaluator(settings, profile(settings)),
            source, target, ssm, {'dimensions':{}, 'diagnostics':[]}, prefer_runtime_recovery=False)
        self.assertNotIn('on-mouseenter="hovered=index"', result['code'])
        after=legacy_stage(settings.repository_root, 'validate', source=source, code=result['code'], ssm=ssm)
        codes={x['code'] for x in after['validation_errors']}
        self.assertNotIn('invalid_san_inline_event_assignment', codes)
        self.assertNotIn('invalid_san_event_handler_syntax', codes)
        self.assertEqual(result['model_calls'], 0)


if __name__=='__main__':
    unittest.main()
