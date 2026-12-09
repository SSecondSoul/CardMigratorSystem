"""A terminal extra option brace is not a business-method body repair."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax

SOURCE='''<template><main><tiny-card/></main></template><script>const TinyCard={template:'<b>{{n}}</b>',data(){return {n:1}},beforeDestroy(){this.cleanup()},methods:{cleanup(){return 1}}};module.exports={components:{TinyCard}}</script>'''
GOOD='''<template><main><tiny-card/></main></template><script>const san=require('san');const child=san.defineComponent({template:'<b>{{n}}</b>',initData(){return {n:1}},cleanup(){return 1},disposed(){this.cleanup()}});module.exports=san.defineComponent({components:{'tiny-card':child}})</script>'''
BROKEN=GOOD.replace('disposed(){this.cleanup()}});','disposed(){this.cleanup()}}});')
WATCH_SOURCE='''<template><b>{{n}}</b></template><script>module.exports={data(){return {n:1}},watch:{n(){this.announce()}},methods:{announce(){return 1}}}</script>'''
WATCH_GOOD='''<template><b>{{n}}</b></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {n:1}},announce(){return 1},watchers:{n(){this.announce()}}})</script>'''
WATCH_BAD=WATCH_GOOD.replace('this.announce()}}})','this.announce()}}}})')


class TerminalOptionSyntaxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_registered_child_terminal_lifecycle_option_closes_at_source_owned_boundary(self):
        for name in ['TinyCard','MetricCard']:
            tag='tiny-card' if name=='TinyCard' else 'metric-card'
            src=SOURCE.replace('TinyCard',name).replace('tiny-card',tag)
            good=GOOD.replace('tiny-card',tag)
            bad=BROKEN.replace('tiny-card',tag)
            r=target_syntax(self.settings,src,bad,normalize=True)
            self.assertEqual(r['after']['status'],'pass',r)
            self.assertEqual(r['code'],good)

    def test_ignored_watchers_is_only_unblocked_for_syntax_not_silently_removed(self):
        r=target_syntax(self.settings,WATCH_SOURCE,WATCH_BAD,normalize=True)
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertEqual(r['code'],WATCH_GOOD)
        self.assertIn('watchers:',r['code'])

    def test_missing_outer_close_after_registered_child_method_wrapper_is_syntax_only(self):
        good=GOOD.replace('cleanup(){return 1},disposed(){this.cleanup()}});',
            'methods:{cleanup(){return 1},disposed(){this.cleanup()}}});')
        bad=good.replace('this.cleanup()}}});','this.cleanup()}});')
        r=target_syntax(self.settings,SOURCE,bad,normalize=True)
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertIn('source_component_option_boundary_missing_brace_v7',str(r['changes']))
        self.assertIn('disposed()',r['code'])
        self.assertIn('cleanup()',r['code'])
        for src,code in [(SOURCE.replace('beforeDestroy','unknownHook'),bad),
            (SOURCE,bad.replace('cleanup(){return 1}','unrelated(){return 1}'))]:
            rejected=target_syntax(self.settings,src,code,normalize=True)
            self.assertNotIn('source_component_option_boundary_missing_brace_v7',str(rejected['changes']))

    def test_unknown_owner_last_role_or_runtime_is_not_guessed(self):
        for source,code in [(SOURCE.replace('beforeDestroy','unknownHook'),BROKEN),
            (SOURCE,BROKEN.replace("'tiny-card':child","'tiny-card':unknown")),
            (SOURCE,BROKEN.replace("const san=require('san')",'const san=outside')),
            (WATCH_SOURCE.replace('watch:{n','watch:{other'),WATCH_BAD)]:
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertEqual(r['after']['status'],'fail')

    def test_known_parent_factory_business_collision_does_not_hide_child_syntax(self):
        source=SOURCE.replace('components:{TinyCard}',
            'components:{TinyCard},data(){return {ready:false}},methods:{initData(){this.ready=true}}')
        good=GOOD.replace("components:{'tiny-card':child}",
            'initData(){return {ready:false}},components:{\'tiny-card\':child},initData(){this.data.set("ready",true)}')
        bad=good.replace('disposed(){this.cleanup()}});','disposed(){this.cleanup()}}});')
        r=target_syntax(self.settings,source,bad,normalize=True)
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertIn('return {ready:false}',r['code'])
        self.assertIn('this.data.set("ready",true)',r['code'])
        no_source_collision=target_syntax(self.settings,SOURCE,bad,normalize=True)
        self.assertNotIn('source_component_option_boundary_extra_brace_v1',str(no_source_collision['changes']))


if __name__=='__main__':unittest.main()
