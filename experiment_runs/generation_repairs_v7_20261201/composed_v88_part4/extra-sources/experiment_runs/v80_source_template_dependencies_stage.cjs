'use strict';
// Source template read-plan only, NOT a component renderer/compiler. No Source
// methods are executed. Closed input-only formatters contribute argument reads;
// unknown computed values or control-flow calls are explicit remaining gates.
const engine=require('node:module').createRequire(require('node:path').join(__dirname,'../migration_system/engine/package.json'));
function compileProfiles(source){
  const {parse}=engine('@vue/compiler-sfc'),dom=engine('@vue/compiler-dom'),parser=engine('@babel/parser'),
    traverse=engine('@babel/traverse').default,t=engine('@babel/types'),h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const result={owners:[],production_admission:false,whole_artifact_proven:false};
  const globals=new Set(['Math','Number','String','Boolean','Date','undefined','NaN','Infinity']);
  const blocked=new Set(['__proto__','prototype','constructor','$parent','$root','$refs','$data','$props','$options']);
  const queries=new Set(['includes','indexOf','join','toLowerCase','toUpperCase','trim','toString','toFixed','replace','split','padStart',
    'getTime','getDate','getMonth','getFullYear','getHours','getMinutes','getSeconds','toLocaleDateString','toLocaleTimeString','toLocaleString','toISOString']);
  const maths=new Set(['abs','min','max','floor','ceil','round','pow','sqrt']);
  try{
    const parsed=parse(source),script=parsed.descriptor.script;
    if(parsed.errors.length||!script||parsed.descriptor.scriptSetup)throw Error('ordinary_source_sfc_required');
    const ast=parser.parse(script.content,{sourceType:'unambiguous'}),parent=h.sourceParent(ast);let program;
    traverse(ast,{Program(p){program=p.scope;p.stop();}});
    if(!h.safe(parent))throw Error('ordinary_source_parent_required');
    const queue=[{object:parent,path:'parent',template:parsed.descriptor.template?.content}],seen=new Set();
    for(const owner of queue){
      if(seen.has(owner.object))throw Error('reused_source_owner_requires_occurrence_proof');seen.add(owner.object);
      const registry=h.one(owner.object,'components')?.value;
      if(h.safe(registry))for(const reg of registry.properties){
        const tag=key(reg).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),child=h.registered(ast,owner.object,tag,false),template=child&&h.one(child.object,'template')?.value;
        if(!child)throw Error('source_registration_unproven');
        queue.push({object:child.object,path:owner.path+'.components.'+tag,
          template:t.isStringLiteral(template)?template.value:t.isTemplateLiteral(template)&&!template.expressions.length?template.quasis[0].value.cooked:null});
      }
      const row={path:owner.path,eligible:false,production_admission:false};result.owners.push(row);
      try{
        if(typeof owner.template!=='string'||['mixins','extends','setup','render','directives'].some(k=>h.one(owner.object,k)))throw Error('source_template_owner_shape');
        const fields=h.declared(owner.object,true),computed=h.one(owner.object,'computed')?.value,methods=h.one(owner.object,'methods')?.value;
        const helpers=new Set();
        function pureInputHelper(name){
          if(helpers.has(name))return true;
          const fn=h.one(methods,name);if(!t.isObjectMethod(fn)||fn.kind!=='method'||fn.async||fn.generator||fn.params.some(p=>!t.isIdentifier(p)))return false;
          const file=t.file(t.program([t.expressionStatement(t.objectExpression([JSON.parse(JSON.stringify(fn))]))]));let valid=true,root;
          traverse(file,{ObjectMethod(p){root=p;p.stop();}});
          root.traverse({ThisExpression(){valid=false;},Super(){valid=false;},
            ReferencedIdentifier(p){const b=p.scope.getBinding(p.node.name);if(!b&&!globals.has(p.node.name)||!b&&program.getBinding(p.node.name))valid=false;},
            AssignmentExpression(){valid=false;},UpdateExpression(){valid=false;},AwaitExpression(){valid=false;},YieldExpression(){valid=false;},
            UnaryExpression(p){if(p.node.operator==='delete')valid=false;},ThrowStatement(){valid=false;},
            NewExpression(p){if(!t.isIdentifier(p.node.callee,{name:'Date'})||program.getBinding('Date'))valid=false;},
            MemberExpression(p){if(!p.node.computed&&blocked.has(p.node.property.name))valid=false;},
            CallExpression(p){const c=p.node.callee;if(p.node.optional){valid=false;return;}
              if(t.isIdentifier(c)&&['String','Number','Boolean'].includes(c.name)&&!p.scope.getBinding(c.name)&&!program.getBinding(c.name))return;
              if(t.isMemberExpression(c)&&!c.computed&&!c.optional){
                if(t.isIdentifier(c.object,{name:'Math'})&&maths.has(c.property.name)&&!program.getBinding('Math'))return;
                if(queries.has(c.property.name))return;
              }
              valid=false;
            }});
          if(valid)helpers.add(name);return valid;
        }
        function expression(n,locals,needed=true){
          if(t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n))return ['literal',n.value];
          if(t.isNullLiteral(n))return ['literal',null];
          if(t.isIdentifier(n)){
            if(locals.has(n.name))return ['local',n.name];
            if(fields.has(n.name))return ['root',n.name];
            if(h.one(computed,n.name))throw Error('computed_invalidation_contract_required:'+n.name);
            if(n.name==='undefined')return ['undefined'];
            if(['NaN','Infinity'].includes(n.name))return ['number',n.name];
            throw Error('unknown_source_read:'+n.name);
          }
          if(t.isMemberExpression(n)&&!n.optional){
            if(!n.computed&&blocked.has(n.property.name))throw Error('source_reflective_member');
            return ['get',expression(n.object,locals),n.computed?expression(n.property,locals):['literal',n.property.name]];
          }
          if(t.isUnaryExpression(n)&&['!','+','-','typeof','void'].includes(n.operator))return ['unary',n.operator,expression(n.argument,locals)];
          if(t.isBinaryExpression(n)&&['+','-','*','/','%','**','===','!==','==','!=','<','<=','>','>='].includes(n.operator))
            return ['binary',n.operator,expression(n.left,locals),expression(n.right,locals)];
          if(t.isLogicalExpression(n)&&['&&','||','??'].includes(n.operator))return ['logical',n.operator,expression(n.left,locals),expression(n.right,locals,needed)];
          if(t.isConditionalExpression(n))return ['conditional',expression(n.test,locals),expression(n.consequent,locals,needed),expression(n.alternate,locals,needed)];
          if(t.isArrayExpression(n)&&n.elements.every(e=>e&&!t.isSpreadElement(e)))return ['array',n.elements.map(e=>expression(e,locals,needed))];
          if(t.isObjectExpression(n)&&n.properties.every(p=>t.isObjectProperty(p)&&!p.computed&&!blocked.has(key(p))))
            return ['object',n.properties.map(p=>[key(p),expression(p.value,locals,needed)])];
          if(t.isTemplateLiteral(n))return ['template',n.quasis.map(q=>q.value.cooked),n.expressions.map(e=>expression(e,locals))];
          if(t.isCallExpression(n)&&!n.optional&&!n.arguments.some(t.isSpreadElement)){
            const c=n.callee;
            if(t.isIdentifier(c)&&pureInputHelper(c.name)){
              if(needed)throw Error('formatter_control_value_not_proven:'+c.name);
              return ['args',n.arguments.map(a=>expression(a,locals,false))];
            }
            if(t.isIdentifier(c)&&['Number','String','Boolean'].includes(c.name)&&!program.getBinding(c.name))return ['native',c.name,n.arguments.map(a=>expression(a,locals))];
            if(t.isMemberExpression(c)&&!c.computed&&t.isIdentifier(c.object,{name:'Math'})&&maths.has(c.property.name)&&!program.getBinding('Math'))
              return ['math',c.property.name,n.arguments.map(a=>expression(a,locals))];
            if(t.isMemberExpression(c)&&!c.computed&&queries.has(c.property.name))return ['query',expression(c.object,locals),c.property.name,n.arguments.map(a=>expression(a,locals))];
          }
          throw Error('source_dependency_expression_unproven:'+n.type);
        }
        const expr=(raw,locals,needed=true)=>expression(parser.parseExpression(raw),locals,needed);
        function list(nodes,locals){
          const result=[];
          for(let i=0;i<nodes.length;i++){
            const node=nodes[i];if(node.type!==1){if(node.type===5)result.push(['display',expr(node.content.content,locals,false)]);continue;}
            const condition=node.props.find(p=>p.type===7&&p.name==='if');
            if(condition){
              const branches=[[expr(condition.exp.content,locals),element(node,locals)]];
              for(let j=i+1;j<nodes.length;j++){
                const next=nodes[j];if(next.type===3||next.type===2&&!next.content.trim())continue;
                const branch=next.type===1&&next.props.find(p=>p.type===7&&['else','else-if'].includes(p.name));
                if(!branch)break;
                branches.push([branch.name==='else'?null:expr(branch.exp.content,locals),element(next,locals)]);i=j;
                if(branch.name==='else')break;
              }
              result.push(['branches',branches]);
            }else if(node.props.some(p=>p.type===7&&['else','else-if'].includes(p.name)))throw Error('unowned_else_branch');
            else result.push(...element(node,locals));
          }
          return result;
        }
        function element(node,locals){
          if(['slot','component','transition','keep-alive','teleport','suspense'].includes(node.tag))throw Error('source_render_owner_unproven');
          const loop=node.props.find(p=>p.type===7&&p.name==='for');
          let inner=new Set(locals),loopPlan;
          if(loop){const m=/^\s*\(?\s*([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s*\)?\s+(?:in|of)\s+([\s\S]+)$/.exec(loop.exp?.content??'');
            if(!m)throw Error('source_loop_scope_unproven');
            loopPlan={value:expr(m[3],locals),item:m[1],index:m[2]};inner.add(m[1]);if(m[2])inner.add(m[2]);}
          const reads=[];
          for(const p of node.props){if(p.type!==7||['for','if','else','else-if','on','pre','cloak'].includes(p.name))continue;
            if(!['bind','model','show','text','html'].includes(p.name)||!p.exp||p.arg&&!p.arg.isStatic)throw Error('source_directive_contract_required');
            reads.push(['read',expr(p.exp.content,inner,false)]);
          }
          const children=list(node.children??[],inner),body=[...reads,...children];
          return loopPlan?[['for',loopPlan.value,loopPlan.item,loopPlan.index,body]]:body;
        }
        row.plan=list(dom.parse(owner.template).children,new Set());row.fields=[...fields].sort();
        row.input_only_helpers=[...helpers].sort();row.eligible=true;
        row.scope='source_ordinary_state_direct_reads_and_closed_argument_only_formatters_no_computed_or_external_object_contract';
        row.native_array_model_contract_proven=false;
        row.ordinary_state_and_source_intrinsics_proven=false;
      }catch(error){row.reason=error.message;}
    }
  }catch(error){result.error=error.message;}
  return result;
}
exports.compileProfiles=compileProfiles;
if(require.main===module){const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(compileProfiles(p.source)));}
