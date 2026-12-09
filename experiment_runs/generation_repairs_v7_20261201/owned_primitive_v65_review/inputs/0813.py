"""Independent sibling defects must not conceal a unique SVG tuple-loop fix."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings

SOURCE='''<template><svg><line x1="0"/><circle v-for="(point,index) in points" :key="index" :cx="point"/></svg></template><script>module.exports={data(){return {points:[1,2]}}}</script>'''
TARGET='''<template><svg><circle s-for="(point,index) in points trackby index" cx="{{point}}"/></svg></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {points:[1,2]}}})</script>'''


class ShiftedSvgLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_source_unique_loop_is_unblocked_without_recreating_missing_sibling(self):
        for source in [SOURCE,SOURCE.replace(':key="index"',':key="\'point-\'+index"')]:
            r=target_syntax(self.settings,source,TARGET,normalize=True)
            self.assertEqual(r['after']['status'],'pass',r)
            self.assertIn('s-for="point, index in points trackby index"',r['code'])
            self.assertNotIn('<line',r['code'])
            self.assertIn('source_unique_sibling_shifted_tuple_loop_v7',str(r['changes']))

    def test_unknown_collection_trackby_namespace_and_outer_scope_are_not_guessed(self):
        for source,code in [(SOURCE,TARGET.replace('in points','in other')),
            (SOURCE,TARGET.replace('trackby index','trackby point')),
            (SOURCE.replace('<circle v-for','<g v-for="group in groups"><circle v-for').replace('/></svg>','/></g></svg>'),TARGET),
            (SOURCE.replace('data(){','components:{circle:Unknown},data(){'),TARGET)]:
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertNotIn('source_unique_sibling_shifted_tuple_loop_v7',str(r['changes']))


if __name__=='__main__':unittest.main()
