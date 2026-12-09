"""Reuse actual frozen TaskItem definitions to probe public notification routing.

Not production admission: no deep-watch/error/keyed-instance claim is made.
"""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from test_public_ref_record_notification_probe_v31 import TARGET as PROBE
from test_finite_class_whitespace_staging_v33 import propose as normalize_classes


class FrozenTaskChildNotificationProbe(unittest.TestCase):
    def test_actual_child_reacts_to_shared_record_leaf_and_keeps_emitted_record_identity(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        code=(root/'frontend_v28_remaining_three/TaskManager/candidate.san').read_text(encoding='utf-8')
        program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8')),{parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),
traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,out={};
for(const side of ['source','code']){const a=parser.parse(parse(p[side]).descriptor.script.content,{sourceType:'unambiguous'});
traverse(a,{VariableDeclarator(path){if(path.node.id.name==='TaskItem')out[side]='const '+generate(path.node).code+';';}});}
process.stdout.write(JSON.stringify(out));'''
        proc=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(source=source,code=code)),
            text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
        definitions=json.loads(proc.stdout)
        self.assertEqual(set(definitions),{'source','code'})
        data="{tasks:[{id:1,title:'One task',priority:'low',dueDate:'2030-01-01',tags:['Work'],assignee:{id:1,name:'Alice'},completed:false,comments:[]}],selectedTask:null,identity:true}"
        source_template='''<main><button class="comment" @click="comment">comment</button><strong>{{identity}}</strong><task-item v-for="(task,index) in tasks" :key="task.id" :task="task" :index="index" :draggable="true" @view="selectTask" @toggle="toggleTaskStatus"/><detail-card v-if="selectedTask" :task="selectedTask"/></main>'''
        source='<template>'+source_template+'</template><script>'+definitions['source']+'''const Detail={props:['task'],template:`<p class="detail">{{task.completed}}|{{task.comments.length}}</p>`};
module.exports={components:{'task-item':TaskItem,'detail-card':Detail},data(){return '''+data+'''},methods:{
selectTask(task){this.identity=task===this.tasks[0];this.selectedTask=task},
toggleTaskStatus(id){const task=this.tasks.find(row=>row.id===id);this.identity=task===this.selectedTask;task.completed=!task.completed},
comment(){const task=this.tasks[0],comments=task.comments;task.comments.push('one');this.identity=task===this.selectedTask&&comments===task.comments}}}</script>'''
        target_template='''<main><button class="comment" on-click="comment">comment</button><strong>{{identity}}</strong><task-item s-for="task,index in tasks trackby task.id" s-ref="__private-task-{{index}}" task="{{task}}" index="{{index}}" draggable="{{true}}" on-view="selectTask" on-toggle="toggleTaskStatus"/><detail-card s-if="selectedTask" s-ref="__private-detail" task="{{selectedTask}}"/></main>'''
        notify='__notify(record,parts){'+PROBE.split('__notify(record,parts){',1)[1].split(',\nselect()',1)[0]
        for a,b in [('rows','tasks'),('selected','selectedTask'),('record','task'),('__private-row-','__private-task-')]:
            notify=notify.replace(a,b)
        target='<template>'+target_template+'</template><script>const san=require("san");const DataTypes=san.DataTypes;'+definitions['code']+'''const Detail=san.defineComponent({dataTypes:{task:san.DataTypes.any},template:`<p class="detail">{{task.completed}}|{{task.comments.length}}</p>`});
module.exports=san.defineComponent({components:{'task-item':TaskItem,'detail-card':Detail},initData(){return '''+data+'},'+notify+''',
selectTask(task){this.data.set('identity',task===this.data.get('tasks')[0]);this.data.set('selectedTask',task)},
toggleTaskStatus(id){const task=this.data.get('tasks').find(row=>row.id===id);this.data.set('identity',task===this.data.get('selectedTask'));task.completed=!task.completed;this.__notify(task,['completed'])},
comment(){const task=this.data.get('tasks')[0],comments=task.comments;task.comments.push('one');this.__notify(task,['comments']);this.data.set('identity',task===this.data.get('selectedTask')&&comments===task.comments)}})</script>'''
        classes=normalize_classes(source,target)
        self.assertIn('source_ordered_class_string_normalization_v33',classes['changes'])
        target=classes['code']
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'view-original-record','type':'click','selector':'.task-content'},
            {'name':'toggle-completion','type':'click','selector':'.task-checkbox'},
            {'name':'append-comment','type':'click','selector':'.comment'},
            {'name':'toggle-back','type':'click','selector':'.task-checkbox'},
            {'name':'view-again','type':'click','selector':'.task-content'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),6)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('#text:true',str(raw['san']['snapshots'][-1]['dom']))


if __name__=='__main__':unittest.main()
