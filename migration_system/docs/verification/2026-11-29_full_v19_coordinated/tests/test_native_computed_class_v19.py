"""Cached computed fields need matching readonly bodies, not name whitelists."""
import unittest
import test_native_fidelity_v19 as native

RULE='source_finite_class_serialization_v19'


class ComputedClassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        native.NativeFidelityTests.setUpClass()
        cls.helper=native.NativeFidelityTests()

    def pair(self):
        source,target=native.pair('<div v-for="item, index in rows" :key="item" :class="{active:index===position,done:index<position}">{{item}}</div><button @click="toggle">go</button>',
            '<div s-for="item, index in rows trackby item" class="{{index===position?\'active\':\'\'}}{{index<position?\' done\':\'\'}}">{{item}}</div><button on-click="toggle">go</button>',
            "{rows:['a','b'],selected:'none',flag:false,draft:{}}")
        return (source.replace('methods:{','computed:{position(){return this.rows.indexOf(this.selected)}},methods:{'),
            target.replace('initData(){','computed:{position(){return this.data.get("rows").indexOf(this.data.get("selected"))}},initData(){'))

    def test_source_and_target_readonly_computed_body_match_under_data_lowering(self):
        source,target=self.pair()
        result=self.helper.norm(source,target)
        self.helper.assert_rule(result,RULE)
        self.assertIn('className=',result['code'])
        self.assertEqual(self.helper.norm(source,result['code'])['code'],result['code'])
        source=source.replace('position','cursor');target=target.replace('position','cursor')
        self.helper.assert_rule(self.helper.norm(source,target),RULE)

    def test_mutation_unknown_call_wrong_target_body_and_nonordinary_array_are_refused(self):
        source,target=self.pair()
        for left,right in [(source.replace('return this.rows.indexOf(this.selected)','this.flag=true;return this.rows.indexOf(this.selected)'),target),
                (source,target.replace('.indexOf(','.lastIndexOf(')),
                (source.replace('this.rows.indexOf(this.selected)','external(this.rows)'),target),
                (source.replace("rows:['a','b']","rows:external()"),target)]:
            with self.subTest(source=left,target=right):
                self.assertNotIn(RULE,[c['rule'] for c in self.helper.norm(left,right)['changes']])

    def test_class_attributes_and_native_css_remain_exact_after_computed_update(self):
        source,target=self.pair()
        css='<style>div[class=""]{color:blue}div[class$=" "]{color:red}</style>'
        source+=css;target+=css
        result=self.helper.norm(source,target)
        self.helper.assert_rule(result,RULE)
        self.helper.browser_equal(source,result['code'],[{'name':'select','type':'click','selector':'button'}])


if __name__=='__main__':
    unittest.main()
