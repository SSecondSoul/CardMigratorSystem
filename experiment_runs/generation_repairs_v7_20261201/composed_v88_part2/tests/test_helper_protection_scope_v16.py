"""A fresh getter proof protects only the owning constructor's original helpers."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_semantic_comparison_v1 import inspect
from test_computed_helper_calls_staging_v16 import SOURCE,TARGET


def pair():
    source=SOURCE.replace('<p>{{points}}</p>','<p>{{points}}</p><span>{{coordX(0)}}</span>')
    code=TARGET.replace('<p>{{points}}</p>','<p>{{points}}</p><span>{{coordX(0)}}</span>')
    source=source.replace("module.exports=", "const Other={props:['data'],template:`<i>{{coordX(0)}}</i>`,methods:{coordX(index){return index+this.data.length}}};module.exports=")
    code=code.replace('module.exports=', "const Other=san.defineComponent({dataTypes:{data:san.DataTypes.any},template:`<i>{{coordX(0)}}</i>`,coordX(index){return index+this.data.get('data').length}});module.exports=")
    source=source.replace("components:{'plot-card':Plot}","components:{'plot-card':Plot,'other-card':Other}")
    code=code.replace("components:{'plot-card':Plot}","components:{'plot-card':Plot,'other-card':Other}")
    return source,code


def legacy(code,protected):
    r=subprocess.run(['node','migration_pipeline/utils/stateful_helper_semantics.cjs'],cwd=PROJECT/'engine',
        input=json.dumps({'code':code,'protected_methods':protected}),text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(r.stdout)


class HelperProtectionScopeTests(unittest.TestCase):
    def test_unprotected_legacy_lifting_really_loses_the_new_getter_witness(self):
        source,code=pair();fixed=inspect(source,code,True)['code']
        before=inspect(source,fixed)
        proof=next(p for p in before['computed_collection_contracts'] if p.get('contract')=='source_owned_existing_readonly_getter_v16')
        self.assertTrue(proof['landed'])
        lifted=legacy(fixed,{})
        self.assertIn('explicit_readonly_inline_helper_dependencies',lifted['changes'])
        broken=inspect(source,lifted['code'])
        self.assertIn('source_existing_readonly_computed_repair_drift',[d['code'] for d in broken['findings']])

    def test_source_protected_owner_is_preserved_without_name_global_whitelists(self):
        source,code=pair();fixed=inspect(source,code,True)['code'];current=inspect(source,fixed)
        protection={}
        for p in current['computed_collection_contracts']:
            if p.get('contract')=='source_owned_existing_readonly_getter_v16' and p['landed']:
                protection[p['target_component_identifier']]=p['helpers']
        self.assertEqual(protection,{'Plot':['coordX','coordY']})
        lifted=legacy(fixed,protection)
        self.assertTrue(lifted['changes']) # Other is not exempt merely by sharing coordX.
        self.assertEqual({p['component'] for p in lifted['proofs']},{'Other'})
        checked=inspect(source,lifted['code'])
        proof=next(p for p in checked['computed_collection_contracts'] if p.get('contract')=='source_owned_existing_readonly_getter_v16')
        self.assertTrue(proof['landed'])
        self.assertEqual(checked['findings'],current['findings'])


if __name__=='__main__':unittest.main()
