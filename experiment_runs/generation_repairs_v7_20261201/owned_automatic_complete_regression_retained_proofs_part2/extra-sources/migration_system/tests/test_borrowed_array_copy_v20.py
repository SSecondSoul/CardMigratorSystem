"""A single-use borrowed alias followed by a detached copy is not a live mutation."""
import json,subprocess,unittest
import test_linear_reorder_v17 as linear


def copied(mode='spread'):
    expression='[...borrowed]' if mode=='spread' else 'borrowed.slice()'
    return linear.TARGET.replace("const list=this.data.get('rows');",
        "const borrowed=this.data.get('rows');const list="+expression+';')


class BorrowedArrayCopyTests(unittest.TestCase):
    def rule(self,code,source=linear.SOURCE):return linear.LinearReorderTests().rule(source,code)

    def test_exact_single_use_copy_and_immediate_commit_are_already_correct(self):
        for mode in ('spread','slice'):
            with self.subTest(mode=mode):
                code=copied(mode);result=self.rule(code)
                self.assertEqual(result['findings'],[])
                self.assertEqual(result['changes'],[])
                self.assertEqual(result['code'],code)
                self.assertTrue(result['proofs'][0]['copied_before_mutation'])

    def test_proof_is_not_tied_to_business_method_or_array_name(self):
        result=self.rule(copied().replace('rows','entries').replace('move','reorder'),
            linear.SOURCE.replace('rows','entries').replace('move','reorder'))
        self.assertEqual(result['findings'],[])

    def test_borrowed_alias_escape_extra_use_effect_and_wrong_copy_are_rejected(self):
        for code in (copied().replace('const list=', 'outside(borrowed);const list='),
                copied().replace('const list=','outside();const list='),
                copied().replace('this.report()', 'outside(borrowed);this.report()'),
                copied().replace('[...borrowed]','other.slice()'),
                copied().replace('const borrowed=','let borrowed=')):
            with self.subTest(code=code):self.assertTrue(self.rule(code)['findings'])

    def test_wrong_guard_index_and_commit_target_still_fail(self):
        for code in (copied().replace('index<1','index<2'),
                copied().replace('splice(index-1','splice(index+1'),
                copied().replace("this.data.set('rows',list)","this.data.set('rows',borrowed)")):
            with self.subTest(code=code):self.assertTrue(self.rule(code)['findings'])

    def test_browser_observes_source_order_and_events_after_reorder(self):
        from card_migration_system.config import load_settings
        from card_migration_system.runtime import profile
        from card_migration_system.adapters.browser import BrowserEvaluator
        settings=load_settings(project_root=linear.PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(linear.SOURCE,copied(),{},
            [{'name':'move','type':'click','selector':'button'}])
        self.assertFalse(raw['san']['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])
        # Execute only these fixed trusted fixtures to capture payloads; the
        # production browser protocol has no top-level `events` field.
        script="""const {createRequire}=require('module'),path=require('path');
const p=JSON.parse(require('fs').readFileSync(0,'utf8')),req=createRequire(path.join(p.engine,'package.json'));
const load=code=>{const m={exports:null};new Function('require','module',req('@vue/compiler-sfc').parse(code).descriptor.script.content)(req,m);return m.exports};
const source=load(p.source.replace('export default','module.exports=')),events=[],targetEvents=[];
const instance=Object.assign(source.data(),source.methods,{$emit:(...a)=>events.push(a)}),Component=load(p.code),target=new Component();
target.fire=(...a)=>targetEvents.push(a);instance.move(1);target.move(1);
console.log(JSON.stringify({events,targetEvents}));"""
        process=subprocess.run(['node','-e',script],input=json.dumps({'engine':str(linear.PROJECT/'engine'),
            'source':linear.SOURCE,'code':copied()}),text=True,encoding='utf-8',capture_output=True,check=True)
        result=json.loads(process.stdout);self.assertEqual(result['events'],result['targetEvents'])
        self.assertEqual(result['events'][0][0],'changed')


if __name__=='__main__':unittest.main()
