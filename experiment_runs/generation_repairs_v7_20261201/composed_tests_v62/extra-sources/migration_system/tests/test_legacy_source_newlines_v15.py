"""The trusted bridge must not create CRCRLF and alter inline template text."""
import unittest
from hashlib import sha256
from test_modular_system import PROJECT
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor

SOURCE='''<template><main><amount-badge :amount="amount"/></main></template>
<script>
const AmountBadge={props:['amount'],template:`
<span>{{Math.abs(amount)}}%</span>
`};
export default {components:{AmountBadge},data(){return {amount:-7}}}
</script>'''
TARGET='''<template><main><amount-badge amount="{{amount}}"/></main></template><script>
const san=require('san');const DataTypes=san.DataTypes;
const Badge=san.defineComponent({dataTypes:{amount:DataTypes.number},template:`
<span>{{Math.abs(amount)}}%</span>
`});module.exports=san.defineComponent({components:{'amount-badge':Badge},initData(){return {amount:-7}}})</script>'''


class LegacySourceNewlinesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ssm=SSMExtractor(PROJECT/'engine').extract(SOURCE.encode(),'Newlines.vue',sha256(SOURCE.encode()).hexdigest())['ssm']

    def rule(self,source):return legacy_stage(PROJECT/'engine','rules',source=source,code=TARGET,ssm=self.ssm)

    def test_lf_crlf_source_routes_share_the_same_source_matched_render_repair(self):
        lf=self.rule(SOURCE);crlf=self.rule(SOURCE.replace('\n','\r\n'))
        self.assertIn('lifted_source_render_calls_with_explicit_operands',str(lf['changes']))
        self.assertEqual(lf,crlf)

    def test_validation_source_proofs_are_not_lost_when_uploaded_file_uses_crlf(self):
        rows=[legacy_stage(PROJECT/'engine','validate',source=s,code=TARGET,ssm=self.ssm)
            for s in (SOURCE,SOURCE.replace('\n','\r\n'))]
        for r in rows:self.assertIn('source_render_call_not_landed',[i['code'] for i in r['validation_errors']])
        self.assertEqual(rows[0]['validation_errors'],rows[1]['validation_errors'])

    def test_genuine_extra_template_newlines_are_not_silently_normalized(self):
        # A changed actual template string must still fail the frozen inline
        # source-definition match. Only transport newline translation is fixed.
        changed=SOURCE.replace('<span>','\n<span>')
        self.assertNotIn('lifted_source_render_calls_with_explicit_operands',str(self.rule(changed)['changes']))


if __name__=='__main__':unittest.main()
