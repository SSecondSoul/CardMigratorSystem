"""Close one native event quote only with a parsed source/target owner witness."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings

SOURCE='''<template><main><picker/></main></template><script>const Picker={props:['mode'],template:`<section><select :value="mode" @change="$emit('choose',$event.target.value)"><option value="one">One</option><option value="two">Two</option></select></section>`};module.exports={components:{Picker}}</script>'''
GOOD='''<template><main><picker/></main></template><script>const san=require('san');const Picker=san.defineComponent({initData(){return {mode:'one'}},template:`<section><select value="{{mode}}" on-change="choose($event)"><option value="one">One</option><option value="two">Two</option></select></section>`,choose(event){this.fire('choose',event.target.value)}});module.exports=san.defineComponent({components:{picker:Picker}})</script>'''
BROKEN=GOOD.replace('on-change="choose($event)"','on-change="choose($event)')


class MissingEventQuoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_missing_quote_is_closed_in_owned_inline_template_without_changing_body(self):
        for handler in ['choose','accept']:
            r=target_syntax(self.settings,SOURCE,BROKEN.replace('choose',handler),normalize=True)
            self.assertEqual(r['after']['status'],'pass',r)
            self.assertIn('source_owned_event_attribute_closing_quote_v7',str(r['changes']))
            self.assertIn('on-change="'+handler+'($event)"',r['code'])
            self.assertIn(handler+"(event){this.fire('"+handler+"',event.target.value)}",r['code'])

    def test_unknown_handler_wrong_source_event_or_scope_is_not_guessed(self):
        for source,code in [(SOURCE,BROKEN.replace('choose($event)','outside($event)')),
            (SOURCE.replace('@change','@input'),BROKEN),
            (SOURCE.replace('<select :value','<select v-if="shown" :value'),BROKEN),
            (SOURCE.replace('const Picker={','const Picker={mixins:[outside],'),BROKEN)]:
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertNotIn('source_owned_event_attribute_closing_quote_v7',str(r['changes']))

    def test_existing_quote_and_tag_like_js_string_are_not_rewritten(self):
        for code in [GOOD,GOOD.replace('choose($event)',"choose('x><y')")]:
            r=target_syntax(self.settings,SOURCE,code,normalize=True)
            self.assertNotIn('source_owned_event_attribute_closing_quote_v7',str(r['changes']))


if __name__=='__main__':unittest.main()
