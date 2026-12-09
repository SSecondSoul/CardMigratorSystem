"""Production key lowering, exact compiler witness and honest fresh gates."""
import json
from hashlib import sha256
import unittest
from unittest.mock import patch
import test_singleton_key_compiler_staging_v40 as emission
import test_key_artifact_roundtrip_staging_v41 as artifact
from test_modular_system import PROJECT
from test_modular_evaluator_compatibility import parse_pair
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.structure import tree_distance
from card_migration_system.stages.normalization import normalize_proposal

CORE=PROJECT/'browser/source-singleton-key.mjs'


class SingletonKeyProductionControls(emission.SingletonKeyCompilerStageTests):
    PRODUCTION_ADMISSION=True
    @classmethod
    def setUpClass(cls):cls.path=patch.object(emission,'STAGE',CORE);cls.path.start()
    @classmethod
    def tearDownClass(cls):cls.path.stop()


class KeyArtifactProductionControls(artifact.KeyArtifactRoundtripStageTests):
    PRODUCTION_ADMISSION=True
    @classmethod
    def setUpClass(cls):
        cls.paths=[patch.object(emission,'STAGE',CORE),patch.object(artifact,'STAGE',CORE)]
        for p in cls.paths:p.start()
    @classmethod
    def tearDownClass(cls):
        for p in reversed(cls.paths):p.stop()

    def test_repeated_artifact_roundtrip_preserves_directives_and_original_whitespace(self):
        for prefix in ('', '"use strict";', '"use strict";\n\n'):
            for computed in ('', "computed:{\n  original(){return this.data.get('index')}\n},"):
                with self.subTest(prefix=prefix,computed=bool(computed)):
                    target=emission.PLAIN.replace('<script>','<script>'+prefix)
                    target=target.replace('module.exports=san.defineComponent({',
                        'module.exports=san.defineComponent({'+computed)
                    compiled=emission.propose(emission.SOURCE,target)['code']
                    for _ in range(4):
                        prepared=artifact.prepare(emission.SOURCE,compiled)
                        self.assertTrue(prepared['ownership_proven'])
                        rebuilt=emission.propose(emission.SOURCE,prepared['code'])['code']
                        self.assertEqual(rebuilt,compiled)
                        compiled=rebuilt


class SingletonKeyProductionDispatch(unittest.TestCase):
    def setUp(self):
        self.settings=load_settings(project_root=PROJECT,environ={})
        self.browser=BrowserEvaluator(self.settings,profile(self.settings))

    def test_real_syntax_entry_compiles_key_and_projects_only_exact_compiler_artifacts(self):
        result=self.browser.syntax(emission.SOURCE,emission.PLAIN,normalize=True)
        self.assertEqual(result['after']['status'],'pass')
        self.assertIn('source_single_keyed_child_v40',str(result['changes']))
        parsed=parse_pair(emission.SOURCE,result['code'])
        self.assertEqual(tree_distance(parsed['source']['tree'],parsed['target']['tree'])['distance'],0)
        self.assertTrue(parsed['target']['single_keyed_child_projection']['ownership_proven'])

    def test_wrong_helper_is_not_erased_from_template_metrics(self):
        result=self.browser.syntax(emission.SOURCE,emission.PLAIN,normalize=True)
        broken=result['code'].replace("return 'null'","return 'changed'")
        self.assertNotEqual(broken,result['code'])
        parsed=parse_pair(emission.SOURCE,broken)
        self.assertNotIn('single_keyed_child_projection',parsed['target'])
        self.assertGreater(tree_distance(parsed['source']['tree'],parsed['target']['tree'])['distance'],0)

    def test_composed_reentry_keeps_key_artifact_after_semantic_analysis(self):
        source=emission.SOURCE
        ssm=SSMExtractor(self.settings.repository_root).extract(source.encode(),'Keyed.vue',sha256(source.encode()).hexdigest())['ssm']
        a=normalize_proposal(self.settings,legacy_stage,self.browser,source,emission.PLAIN,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        b=normalize_proposal(self.settings,legacy_stage,self.browser,source,a['code'],ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertEqual(a['code'],b['code'])
        self.assertEqual(b['passes'][-1]['phase'],'render_artifact_finalization')
        self.assertIn('prepare_source_single_keyed_child_artifact_v41',str(b['changes']))

    def test_actual_frozen_task_form_keeps_remaining_watch_and_mutation_failures(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'full_known_corpus_gate_v38/TaskManager/candidate.san').read_text(encoding='utf8')
        ssm=json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        result=normalize_proposal(self.settings,legacy_stage,self.browser,source,code,ssm,row['assessment'],prefer_runtime_recovery=False)
        self.assertIn('source_single_keyed_child_v40',str(result['changes']))
        checked=legacy_stage(self.settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        codes={e['code'] for e in checked['validation_errors']}
        self.assertNotIn('invalid_component_prop_two_way_binding',codes)
        self.assertTrue({'nested_state_mutation','source_parent_watch_not_landed','source_parent_watch_exception_policy_unproven'}<=codes)


if __name__=='__main__':unittest.main()
