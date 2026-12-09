"""Combine staged source-bound edits with the real production normalizer."""
import json
import unittest
from test_modular_system import PROJECT
from test_inline_any_props_staging_v12 import propose as props_proposal
from test_redundant_model_handlers_staging_v12 import propose as model_proposal
from test_child_factory_bootstrap_staging_v13 import propose as factory_proposal
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.stages.normalization import normalize_proposal


class FormPipelineStagingTests(unittest.TestCase):
    def test_real_frozen_child_contracts_close_but_other_real_failures_remain(self):
        root=PROJECT.parent
        capsule=root/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((capsule/'before/corpus.json').read_bytes())
                 if r['sample']['id']=='TaskManager')
        source=(root/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(capsule/'full_known_corpus_gate_v11/TaskManager/candidate.san').read_text(encoding='utf-8')
        ssm=json.loads((root/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        before=json.loads((capsule/'full_known_corpus_gate_v11/TaskManager/static.json').read_bytes())
        old={d['code'] for d in before['validation_errors']}
        self.assertIn('source_child_factory_not_landed',old)
        self.assertIn('source_child_watch_not_landed',old)
        p=props_proposal(source,target)
        self.assertTrue(p['edits'])
        m=model_proposal(source,p['code'])
        self.assertTrue(m['edits'])
        f=factory_proposal(source,m['code'])
        self.assertTrue(f['edits'])
        settings=load_settings(project_root=PROJECT,environ={})
        browser=BrowserEvaluator(settings,profile(settings))
        normalized=normalize_proposal(settings,legacy_stage,browser,source,f['code'],ssm,
                                      row['assessment'],prefer_runtime_recovery=False)
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=normalized['code'],ssm=ssm)
        codes={d['code'] for d in checked['validation_errors']}
        for fixed in ('source_child_factory_not_landed','source_child_watch_not_landed',
                      'invalid_san_init_data_store_access','vue_props_option'):
            self.assertNotIn(fixed,codes)
        # This is family-level evidence, never a fabricated overall pass.
        self.assertFalse(checked['validation_passed'])
        self.assertIn('source_parent_watch_not_landed',codes)
        self.assertEqual(normalized['model_calls'],0)
        self.assertEqual(factory_proposal(source,normalized['code'])['edits'],[])
        self.assertEqual(model_proposal(source,normalized['code'])['edits'],[])


if __name__=='__main__':unittest.main()
