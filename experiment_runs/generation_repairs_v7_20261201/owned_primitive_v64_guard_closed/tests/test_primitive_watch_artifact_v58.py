"""Round-trip proof must not hide altered callbacks, helpers or conditions."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_primitive_watch_registration_staging_v43 import SOURCE,TARGET


def inspect(source,code,action='compile'):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(p.action==='compile'?api.compilePrimitiveArtifact(p.source,p.code,require):api.inspectPrimitiveArtifact(p.source,p.code,require)));})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,'action':action,
        'stage':str(PROJECT.parent/'experiment_runs/v58_primitive_watch_artifact_stage.mjs')}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


class PrimitiveWatchArtifactTests(unittest.TestCase):
    def test_complete_projection_restores_exact_original_bytes(self):
        compiled=inspect(SOURCE,TARGET)
        self.assertTrue(compiled['eligible'],compiled.get('reason'))
        self.assertFalse(compiled['full_template_or_component_stored'])
        proof=inspect(SOURCE,compiled['code'],'inspect')
        self.assertTrue(proof['landed'],proof.get('reason'))
        self.assertEqual(proof['projection'],TARGET)
        self.assertFalse(proof['production_admission'])

    def test_runtime_body_callback_order_and_provenance_changes_are_not_projected(self):
        compiled=inspect(SOURCE,TARGET)
        self.assertTrue(compiled['eligible'],compiled.get('reason'))
        code=compiled['code']
        variants=[code.replace('previous[index]=current;row.run(current,old)','row.run(current,old);previous[index]=current'),
                  code.replace('q.enqueue(0)','q.enqueue(1)'),
                  code.replace('q.start();','q.start();this.data.set("a",false);'),
                  code.replace('source_native_primitive_watch_render_v58','untrusted_contract',1)]
        for altered in variants:
            self.assertNotEqual(altered,code)
            self.assertFalse(inspect(SOURCE,altered,'inspect')['landed'])

    def test_inline_option_template_does_not_require_storing_a_complete_template_copy(self):
        template=TARGET.split('<template>',1)[1].split('</template>',1)[0]
        code=TARGET.replace('<template>'+template+'</template>','',1).replace('san.defineComponent({','san.defineComponent({template:`'+template+'`,',1)
        compiled=inspect(SOURCE,code)
        self.assertTrue(compiled['eligible'],compiled.get('reason'))
        self.assertFalse(compiled['full_template_or_component_stored'])
        self.assertFalse(any(template in v for v in compiled['metadata'].values() if isinstance(v,str)))
        checked=inspect(SOURCE,compiled['code'],'inspect')
        self.assertTrue(checked['landed'],checked.get('reason'))
        self.assertFalse(checked['original_template_literal_bytes_preserved'])
        self.assertIn("record(name,value,old){this.data.set('events'",checked['projection'])

    def test_actual_outer_template_conditions_and_existing_disposal_roundtrip(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v54_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        compiled=inspect(source,code)
        self.assertTrue(compiled['eligible'],compiled.get('reason'))
        self.assertEqual(len(compiled['metadata']['conditions']),1)
        self.assertNotIn('original_template',compiled['metadata'])
        checked=inspect(source,compiled['code'],'inspect')
        self.assertTrue(checked['landed'],checked.get('reason'))
        self.assertEqual(checked['projection'],code)
        condition=compiled['metadata']['conditions'][0]['compiled']
        self.assertFalse(inspect(source,compiled['code'].replace(condition,'s-if="true"',1),'inspect')['landed'])


if __name__=='__main__':unittest.main()
