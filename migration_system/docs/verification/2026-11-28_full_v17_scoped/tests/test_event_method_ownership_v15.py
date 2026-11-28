"""Callable parent handlers are AST-owned, not the appearance of name(...)."""
import unittest
from hashlib import sha256
from test_modular_system import PROJECT
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor

SOURCE='''<template><button @click="clearFilter">clear</button></template><script>
export default {methods:{clearFilter(){}}}</script>'''
TARGET='''<template><button on-click="clearFilter">clear</button></template><script>
const san=require('san');PREFIX
module.exports=san.defineComponent({initData(){return {}},HANDLER})</script>'''


class EventMethodOwnershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ssm=SSMExtractor(PROJECT/'engine').extract(SOURCE.encode(),'HandlerOwner.vue',sha256(SOURCE.encode()).hexdigest())['ssm']

    def codes(self,handler,prefix=''):
        r=legacy_stage(PROJECT/'engine','validate',source=SOURCE,
            code=TARGET.replace('PREFIX',prefix).replace('HANDLER',handler),ssm=self.ssm)
        return [d['code'] for d in r['validation_errors']]

    def test_ordinary_quoted_function_property_and_const_bound_functions_count(self):
        for handler,prefix in (
            ('clearFilter(){}',''),('"clearFilter"(){}',''),("'clearFilter'(){}",''),
            ('clearFilter:function(){}',''),('"clearFilter":function(){}',''),
            ('clearFilter:handler','const handler=function(){};'),
            ('clearFilter:handler','function handler(){};'),
        ):
            with self.subTest(handler=handler):self.assertNotIn('missing_event_handlers',self.codes(handler,prefix))

    def test_calls_strings_comments_children_and_unexported_functions_are_not_handlers(self):
        for prefix in ('/*clearFilter(){}*/', 'const text="clearFilter(){}";',
            'function clearFilter(){};', 'function unused(){clearFilter()};',
            'const Child=san.defineComponent({clearFilter(){}});'):
            with self.subTest(prefix=prefix):self.assertIn('missing_event_handlers',self.codes('',prefix))

    def test_unknown_noncallable_duplicate_mutable_and_lexical_this_handlers_fail_closed(self):
        for handler,prefix in (
            ('clearFilter:42',''),('clearFilter:unknown',''),('clearFilter:()=>this.value',''),
            ('clearFilter(){},clearFilter:0',''),('...options',''),
            ('clearFilter:handler','let handler=function(){};handler=0;'),
            ('clearFilter(){}','const module={};'),
        ):
            with self.subTest(handler=handler,prefix=prefix):self.assertIn('missing_event_handlers',self.codes(handler,prefix))


if __name__=='__main__':unittest.main()
