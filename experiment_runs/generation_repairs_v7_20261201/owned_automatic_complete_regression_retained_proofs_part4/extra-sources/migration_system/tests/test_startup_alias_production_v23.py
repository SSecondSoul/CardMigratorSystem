"""Production startup-prefix proof, including a non-equivalent-helper control."""
import json
import subprocess
import unittest

from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings


class ExistingStartupAliasProductionTests(unittest.TestCase):
    def test_node_controls_execute_the_production_module(self):
        result=subprocess.run(['node','--test','--test-reporter=tap',str(PROJECT/'tests/startup_alias_production_v23.test.mjs')],
            cwd=PROJECT,encoding='utf-8',text=True,capture_output=True,timeout=90)
        self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
        self.assertIn('# tests 17',result.stdout)
        self.assertIn('# fail 0',result.stdout)

    def test_actual_syntax_entrypoint_repairs_only_existing_alias_call(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='MonitoringDashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        code=(root/'frontend_v21_remaining_three/MonitoringDashboard/candidate.san').read_text(encoding='utf-8')
        settings=load_settings(project_root=PROJECT,environ={})
        result=target_syntax(settings,source,code,normalize=True)
        changes=[e for e in result['changes'] if e['rule']=='source_owned_existing_startup_alias_v23']
        self.assertEqual(len(changes),1)
        self.assertEqual(changes[0]['replacement'],'this.initDataImpl();')
        self.assertEqual(result['after']['status'],'pass')
        self.assertEqual(target_syntax(settings,source,result['code'],normalize=True)['code'],result['code'])


if __name__=='__main__':unittest.main()
