// Development proposal only. Whole source method restoration for an unobserved
// ordinary array push or one selected-record mutation; no global mutation waiver.
module.exports=function(require){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc');
  const {createHash}=require('crypto');
  const {one,safe,sourceParent,declared,arrayPath,walk,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object);
  const compact=n=>generate(clean(n),{compact:true,comments:false}).code;
  const method=(o,n)=>{const m=one(o,n);return t.isObjectMethod(m)&&m.kind==='method'&&!m.async&&!m.generator
    &&m.params.every(t.isIdentifier)&&!m.body.directives?.length?m:null;};
  const reject=['components','mixins','extends','watch','watchers','setup','errorCaptured'];
  const reserved=new Set(['data','initData','inited','created','attached','compiled','updated','disposed','dispose',
    'attach','detach','watch','fire','error','constructor','prototype','__proto__','template','components','computed','dataTypes']);
  const dataGet=n=>t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(n)]);
  const commit=(field)=>t.expressionStatement(t.callExpression(parser.parseExpression('this.data.set'),
    [t.stringLiteral(field),dataGet(field),t.objectExpression([t.objectProperty(t.identifier('force'),t.booleanLiteral(true))])]));
  const recordCommit=(field,assignment)=>{
    const row=assignment.left.object,property=assignment.left.property.name;
    const index=t.callExpression(t.memberExpression(dataGet(field),t.identifier('indexOf')),[t.cloneNode(row)]);
    // Public DataChangeInfo/AccessorExpr from the pinned San typings: SET=1,
    // ACCESSOR=4, STRING=1, NUMBER=2. Construct the accessor directly so an
    // ordinary source parameter named `san` cannot capture san.parseExpr.
    const segment=(type,value)=>t.objectExpression([t.objectProperty(t.identifier('type'),t.numericLiteral(type)),
      t.objectProperty(t.identifier('value'),value)]);
    const expression=t.objectExpression([t.objectProperty(t.identifier('type'),t.numericLiteral(4)),
      t.objectProperty(t.identifier('paths'),t.arrayExpression([segment(1,t.stringLiteral(field)),segment(2,index),segment(1,t.stringLiteral(property))]))]);
    return t.expressionStatement(t.callExpression(parser.parseExpression('this.data.fire'),[t.objectExpression([
      t.objectProperty(t.identifier('type'),t.numericLiteral(1)),t.objectProperty(t.identifier('expr'),expression),
      t.objectProperty(t.identifier('value'),t.cloneNode(assignment.left,true)),
      t.objectProperty(t.identifier('option'),t.objectExpression([t.objectProperty(t.identifier('force'),t.booleanLiteral(true))]))])]));
  };
  function run(input){
    const result={code:input.code,changes:[],proofs:[],reviews:[],production_admission:false};
    try{
      const a=parse(input.vue),b=parse(input.code);
      if(a.errors.length||b.errors.length||!a.descriptor.script||!b.descriptor.script||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return result;
      const sourceAst=parser.parse(a.descriptor.script.content,{sourceType:'unambiguous'}),targetAst=parser.parse(b.descriptor.script.content,{sourceType:'unambiguous'}),
        root=sourceParent(sourceAst),target=parentOf(targetAst),methods=one(root,'methods')?.value;
      if(!safe(root)||!safe(target)||!safe(methods)||reject.some(k=>one(root,k)||one(target,k))||one(target,'methods'))return result;
      if(['data','watch','fire','$emit'].some(k=>one(methods,k)||one(target,k)))return result;
      if(sourceAst.program.body.length!==1)return result;
      if(targetAst.program.body.some(s=>t.isVariableDeclaration(s)?s.kind!=='const'||s.declarations.some(d=>
        !t.isIdentifier(d.id)||!['san','DataTypes'].includes(d.id.name)||d.id.name==='DataTypes'
          &&!(t.isMemberExpression(d.init)&&!d.init.computed&&t.isIdentifier(d.init.object,{name:'san'})&&t.isIdentifier(d.init.property,{name:'DataTypes'}))):
        !(t.isExpressionStatement(s)&&t.isAssignmentExpression(s.expression,{operator:'='})
          &&t.isMemberExpression(s.expression.left)&&!s.expression.left.computed&&t.isIdentifier(s.expression.left.object,{name:'module'})
          &&t.isIdentifier(s.expression.left.property,{name:'exports'})&&t.isCallExpression(s.expression.right)
          &&t.isMemberExpression(s.expression.right.callee)&&!s.expression.right.callee.computed
          &&t.isIdentifier(s.expression.right.callee.object,{name:'san'})&&t.isIdentifier(s.expression.right.callee.property,{name:'defineComponent'})
          &&s.expression.right.arguments.length===1&&s.expression.right.arguments[0]===target)))return result;
      let native=true;
      for(const ast of [sourceAst,targetAst])traverse(ast,{
        Scope(p){if(['Object','Array','Number','Math','Promise','Reflect'].some(n=>p.scope.hasOwnBinding(n)))native=false;},
        ThisExpression(p){if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node||p.parent.computed)native=false;},
        MemberExpression(p){const n=p.node;if(own(n)&&['watch','$watch','$refs','$el','$data'].includes(n.property.name))native=false;
          if(own(n)&&ast===sourceAst&&(/^[_$]/.test(n.property.name)&&n.property.name!=='$emit'))native=false;
          if(own(n)&&ast===targetAst&&n.property.name==='data'){
            const parent=p.parentPath,next=parent.parentPath;
            if(!parent.isMemberExpression()||parent.node.object!==n||parent.node.computed
              ||!['get','set','fire','push','pop','shift','unshift','splice','remove'].includes(parent.node.property.name)
              ||!next.isCallExpression()||next.node.callee!==parent.node)native=false;
          }
          if(!n.computed&&['__proto__','prototype','constructor'].includes(n.property.name))native=false;},
        AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;
          if(t.isIdentifier(n)&&['Object','Array','Math','Number','globalThis','window','san','DataTypes','require','module'].includes(n.name)
            &&!(t.isMemberExpression(p.node.left)&&!p.node.left.computed&&t.isIdentifier(p.node.left.object,{name:'module'})
              &&t.isIdentifier(p.node.left.property,{name:'exports'})&&p.parentPath.parentPath.isProgram()))native=false;
          let base=p.node.left;while(t.isMemberExpression(base)&&t.isMemberExpression(base.object))base=base.object;
          if(own(base)&&(ast===targetAst?['data','watch','fire']:['$emit','$watch']).includes(base.property.name))native=false;
        },
        ReferencedIdentifier(p){const name=p.node.name;
          if(['Promise','Reflect','Proxy','eval','Function','globalThis','window','document','setTimeout','setInterval','queueMicrotask'].includes(name)
            &&!p.scope.getBinding(name))native=false;
          if(['Object','Array','Math','Number'].includes(name)&&!p.scope.getBinding(name)){
            const parent=p.parentPath,n=parent.node;
            if(parent.isObjectProperty()&&!n.computed&&key(n)==='type'&&n.value===p.node)return;
            if(name==='Number'&&parent.isCallExpression()&&n.callee===p.node)return;
            if(parent.isMemberExpression()&&!n.computed&&n.object===p.node&&parent.parentPath.isCallExpression()
              &&parent.parentPath.node.callee===n&&(name==='Object'&&n.property.name==='assign'
                &&t.isObjectExpression(parent.parentPath.node.arguments[0])&&!parent.parentPath.node.arguments[0].properties.length
                ||name==='Array'&&n.property.name==='isArray'||name==='Math'&&['round','floor','ceil','trunc','abs','min','max','pow'].includes(n.property.name)))return;
            native=false;
          }
        }
      });
      let san;traverse(targetAst,{Program(p){san=p.scope.getBinding('san');p.stop();}});
      if(!native||!san?.constant||san.kind!=='const'||!t.isCallExpression(san.path.node.init)
        ||!t.isIdentifier(san.path.node.init.callee,{name:'require'})||san.path.node.init.arguments.length!==1
        ||!t.isStringLiteral(san.path.node.init.arguments[0],{value:'san'}))return result;
      const fields=declared(root,true),data=method(root,'data'),values=data?.body.body.length===1&&data.body.body[0].argument;
      if(!safe(values))return result;
      const targetFactory=method(target,'initData'),targetValues=targetFactory?.body.body.length===1&&targetFactory.body.body[0].argument;
      if(!safe(targetValues))return result;
      const arrays=new Set([...fields].filter(f=>one(values,f)&&(arrayPath(root,[f])||(()=>{
        const n=one(values,f)?.value;
        return t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&own(n.callee.object)
          &&n.callee.property.name==='map'&&arrayPath(root,[n.callee.object.property.name]);
      })())));
      for(const field of [...arrays])if(one(methods,field)||one(one(root,'props')?.value,field)
        ||one(one(root,'computed')?.value,field)||one(one(target,'computed')?.value,field)
        ||!t.isArrayExpression(one(targetValues,field)?.value))arrays.delete(field);
      // A leaf notification is sufficient only for fresh top-level records
      // which never escape into another state root or a shared computed view.
      // Do not infer that property from an Array type alone.
      const simpleKey=p=>!p.computed&&typeof key(p)==='string'&&!['__proto__','prototype','constructor','toString','valueOf'].includes(key(p));
      const plainRecord=n=>safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&simpleKey(p));
      const json=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
        ||t.isArrayExpression(n)&&n.elements.every(v=>v&&json(v))||plainRecord(n)&&n.properties.every(p=>json(p.value));
      const cloneMap=n=>{
        const f=t.isCallExpression(n)&&n.arguments.length===1&&n.arguments[0],v=f?.body;
        return t.isArrowFunctionExpression(f)&&!f.async&&f.params.length===1&&t.isIdentifier(f.params[0])
          &&t.isCallExpression(v)&&t.isMemberExpression(v.callee)&&!v.callee.computed&&t.isIdentifier(v.callee.object,{name:'Object'})
          &&t.isIdentifier(v.callee.property,{name:'assign'})&&v.arguments.length===2&&t.isObjectExpression(v.arguments[0])
          &&!v.arguments[0].properties.length&&t.isIdentifier(v.arguments[1],{name:f.params[0].name});
      };
      function freshArray(n){return t.isArrayExpression(n)&&n.elements.every(v=>plainRecord(v)&&json(v))
        ||t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&t.isIdentifier(n.callee.property,{name:'map'})
          &&own(n.callee.object)&&arrayPath(root,[n.callee.object.property.name])&&cloneMap(n);}
      function scalarOwner(path){let owner=path.getFunctionParent();while(owner?.isArrowFunctionExpression())owner=owner.getFunctionParent();
        const fn=owner?.node,body=fn?.body?.body,v=body?.length===1&&t.isReturnStatement(body[0])&&body[0].argument;
        if(!t.isObjectMethod(fn)||!v||!(t.isMemberExpression(v)&&!v.computed&&t.isIdentifier(v.property,{name:'length'})
          ||t.isCallExpression(v)&&t.isMemberExpression(v.callee)&&!v.callee.computed&&t.isIdentifier(v.callee.property,{name:'join'})))return false;
        let ok=true;walk(fn.body,n=>{
          if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)||t.isNewExpression(n))ok=false;
          if(t.isCallExpression(n)&&!(t.isMemberExpression(n.callee)&&!n.callee.computed&&['map','filter','slice','join'].includes(n.callee.property.name)))ok=false;
        });return ok;
      }
      function fieldGraph(field){
        if(!freshArray(one(values,field)?.value))return false;
        let ok=true;
        const rootRead=n=>own(n)&&n.property.name===field;
        const rootCall=(n,name)=>t.isCallExpression(n)&&!n.optional&&t.isMemberExpression(n.callee)&&!n.callee.computed
          &&t.isIdentifier(n.callee.property,{name})&&rootRead(n.callee.object);
        const pureRead=n=>t.isIdentifier(n)||t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
          ||t.isMemberExpression(n)&&!n.computed&&t.isIdentifier(n.object)&&simpleKey({key:n.property,computed:false})
          ||own(n)&&fields.has(n.property.name)&&!one(one(root,'computed')?.value,n.property.name)
          ||t.isBinaryExpression(n)&&pureRead(n.left)&&pureRead(n.right)
          ||t.isLogicalExpression(n)&&pureRead(n.left)&&pureRead(n.right)
          ||t.isUnaryExpression(n)&&['!','+','-'].includes(n.operator)&&pureRead(n.argument);
        const predicate=n=>t.isArrowFunctionExpression(n)&&!n.async&&n.params.length===1&&t.isIdentifier(n.params[0])&&pureRead(n.body);
        traverse(sourceAst,{MemberExpression(p){if(!rootRead(p.node))return;
          const parent=p.parentPath,n=parent.node;
          if(parent.isAssignmentExpression()&&n.left===p.node){
            if(n.operator!=='='||!(freshArray(n.right)||rootCall(n.right,'filter')||rootCall(n.right,'slice')))ok=false;
            return;
          }
          if(!parent.isMemberExpression()||n.object!==p.node||n.computed){ok=false;return;}
          if(n.property.name==='length')return;
          const call=parent.parentPath,c=call.node;
          if(!call.isCallExpression()||c.callee!==n||c.optional){ok=false;return;}
          if(n.property.name==='push'){if(!c.arguments.length||!c.arguments.every(plainRecord))ok=false;return;}
          if(n.property.name==='splice'){
            for(const arg of call.get('arguments').slice(2)){
              if(plainRecord(arg.node))continue;
              const b=t.isIdentifier(arg.node)&&arg.scope.getBinding(arg.node.name),d=b?.path.node,x=d?.init;
              if(!b?.constant||b.kind!=='const'||b.referencePaths.length!==1||b.referencePaths[0].node!==arg.node
                ||!t.isMemberExpression(x)||!x.computed||!t.isNumericLiteral(x.property,{value:0})
                ||!rootCall(x.object,'splice')||x.object.arguments.length!==2||!t.isNumericLiteral(x.object.arguments[1],{value:1}))ok=false;
            }return;
          }
          if(n.property.name==='find'){
            if(c.arguments.length!==1||!predicate(c.arguments[0])){ok=false;return;}
            const d=call.parentPath,b=d.isVariableDeclarator()&&t.isIdentifier(d.node.id)&&d.scope.getBinding(d.node.id.name);
            if(!b?.constant||b.kind!=='const'){ok=false;return;}
            for(const ref of b.referencePaths){const parent=ref.parentPath,q=parent.node;
              if(parent.isMemberExpression()&&q.object===ref.node&&!q.computed&&simpleKey({key:q.property,computed:false})){
                if(parent.parentPath.isCallExpression()&&parent.parentPath.node.callee===q)ok=false;
              }else if(!(parent.isCallExpression()&&t.isMemberExpression(q.callee)&&!q.callee.computed
                &&t.isIdentifier(q.callee.object,{name:'Object'})&&t.isIdentifier(q.callee.property,{name:'assign'})
                &&q.arguments.indexOf(ref.node)>0&&t.isObjectExpression(q.arguments[0])&&!q.arguments[0].properties.length))ok=false;
            }return;
          }
          if(scalarOwner(p))return;
          if(n.property.name==='map'&&cloneMap(c))return;
          if(['filter','slice'].includes(n.property.name)&&call.parentPath.isAssignmentExpression()
            &&call.parentPath.node.right===c&&rootRead(call.parentPath.node.left)){
            if(n.property.name==='filter'&&(c.arguments.length!==1||!predicate(c.arguments[0])))ok=false;
            return;
          }
          ok=false;
        }});
        return ok;
      }
      for(const field of [...arrays])if(!fieldGraph(field))arrays.delete(field);
      const numeric=new Set(values.properties.filter(p=>t.isNumericLiteral(p.value)).map(key));
      function scalarUpdate(n){
        if(!own(n.argument)||!numeric.has(n.argument.property.name)||!['++','--'].includes(n.operator))throw Error('numeric_update_unproven');
        const local=t.identifier('__sourceNumericValue_v11'),old=t.identifier('__sourceNumericResult_v11'),name=n.argument.property.name;
        return t.callExpression(t.arrowFunctionExpression([],t.blockStatement([
          t.variableDeclaration('let',[t.variableDeclarator(local,dataGet(name))]),
          t.variableDeclaration('const',[t.variableDeclarator(old,t.updateExpression(n.operator,t.cloneNode(local),n.prefix))]),
          t.expressionStatement(t.callExpression(parser.parseExpression('this.data.set'),[t.stringLiteral(name),t.cloneNode(local)])),
          t.returnStatement(old)])),[]);
      }
      function lower(n,parent=null){
        if(Array.isArray(n))return n.map(v=>lower(v,parent));if(!n||typeof n!=='object')return n;
        if(t.isFunction(n)&&!t.isArrowFunctionExpression(n))throw Error('nested_receiver_unproven');
        if(t.isUpdateExpression(n)&&own(n.argument))return scalarUpdate(n);
        if(t.isAssignmentExpression(n)&&own(n.left)){
          if(n.operator!=='='||!fields.has(n.left.property.name)||!t.isExpressionStatement(parent))throw Error('state_assignment_unproven');
          return t.callExpression(parser.parseExpression('this.data.set'),[t.stringLiteral(n.left.property.name),lower(n.right,n)]);
        }
        if(t.isCallExpression(n)&&own(n.callee)){
          const name=n.callee.property.name;
          if(n.optional||n.arguments.some(t.isSpreadElement))throw Error('source_call_unproven');
          if(name==='$emit'){
            if(n.arguments.length!==2||!t.isStringLiteral(n.arguments[0]))throw Error('source_emit_unproven');
            return t.callExpression(parser.parseExpression('this.fire'),n.arguments.map(v=>lower(v,n)));
          }
          if(!method(methods,name))throw Error('source_method_dependency_unproven');
          return {...n,arguments:n.arguments.map(v=>lower(v,n))};
        }
        if(own(n)){
          if(!fields.has(n.property.name))throw Error('source_state_read_unproven');
          return dataGet(n.property.name);
        }
        if(t.isThisExpression(n))throw Error('instance_escape_unproven');
        const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=lower(v,n);
        return out;
      }
      const edits=[];
      function closed(fn){let valid=true;traverse(sourceAst,{ReferencedIdentifier(p){
        if(p.node.start<fn.start||p.node.end>fn.end)return;
        const b=p.scope.getBinding(p.node.name);
        if(b?(b.path.node.start<fn.start||b.path.node.end>fn.end):!['Object','Array','Number','Math','undefined','NaN','Infinity'].includes(p.node.name))valid=false;
      }});return valid;}
      for(const source of methods.properties){
        const name=key(source),destination=method(target,name);if(!/^[A-Za-z][\w$]*$/.test(name??'')||reserved.has(name)
          ||one(values,name)||one(targetValues,name)||one(one(root,'props')?.value,name)||one(one(root,'computed')?.value,name)
          ||!method(methods,name)||!destination||compact(t.arrayExpression(source.params))!==compact(t.arrayExpression(destination.params)))continue;
        try{
          if(!closed(source))throw Error('source_capture_unproven');
          const aliases=new Map(),mutations=[],dependencies=new Set();
          for(const s of source.body.body)if(t.isVariableDeclaration(s,{kind:'const'})&&s.declarations.length===1){
            const d=s.declarations[0],n=d.init;
            if(t.isIdentifier(d.id)&&t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed
              &&t.isIdentifier(n.callee.property,{name:'find'})&&own(n.callee.object)&&arrays.has(n.callee.object.property.name)){
              const predicate=n.arguments[0];
              if(n.arguments.length!==1||!t.isArrowFunctionExpression(predicate)||predicate.async||predicate.params.length!==1
                ||!t.isIdentifier(predicate.params[0])||!t.isBinaryExpression(predicate.body,{operator:'==='})
                ||!t.isMemberExpression(predicate.body.left)||predicate.body.left.computed
                ||!t.isIdentifier(predicate.body.left.object,{name:predicate.params[0].name})
                ||!t.isIdentifier(predicate.body.right)||!source.params.some(p=>p.name===predicate.body.right.name))throw Error('record_lookup_predicate_unproven');
              aliases.set(d.id.name,n.callee.object.property.name);
            }
          }
          for(const s of source.body.body){
            const n=t.isExpressionStatement(s)&&s.expression;
            if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&t.isIdentifier(n.callee.property,{name:'push'})
              &&own(n.callee.object)&&arrays.has(n.callee.object.property.name))mutations.push({statement:s,field:n.callee.object.property.name});
            if(t.isAssignmentExpression(n,{operator:'='})&&t.isMemberExpression(n.left)&&!n.left.computed
              &&t.isIdentifier(n.left.object)&&aliases.has(n.left.object.name))mutations.push({statement:s,field:aliases.get(n.left.object.name)});
          }
          if(mutations.length!==1)continue;
          walk(source.body,n=>{
            if(t.isMemberExpression(n)&&own(n.object)&&arrays.has(n.object.property.name)){
              if(n.computed||!['push','find','length'].includes(n.property.name))throw Error('additional_array_read_or_alias_unproven');
            }
            if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})){
              let base=n.left??n.argument;while(t.isMemberExpression(base))base=base.object;
              if(t.isIdentifier(base)&&aliases.has(base.name)&&n!==mutations[0].statement.expression)throw Error('additional_record_mutation_unproven');
            }
          });
          traverse(sourceAst,{MemberExpression(p){const n=p.node;
            if(n.start<source.start||n.end>source.end||!own(n)||!arrays.has(n.property.name))return;
            const parent=p.parentPath;
            if(!parent.isMemberExpression()||parent.node.object!==n||parent.node.computed
              ||!['push','find','length'].includes(parent.node.property.name))throw Error('live_array_alias_escape_unproven');
            if(parent.node.property.name==='length')return;
            if(!parent.parentPath.isCallExpression()||parent.parentPath.node.callee!==parent.node)throw Error('native_array_method_escape_unproven');
          }});
          walk(source.body,n=>{if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&own(n.callee.object)
            &&arrays.has(n.callee.object.property.name)&&['push','pop','shift','unshift','splice','sort','reverse','fill','copyWithin'].includes(n.callee.property.name)
            &&n!==mutations[0].statement.expression)throw Error('additional_array_mutation_unproven');});
          walk(source.body,n=>{if(t.isCallExpression(n)&&own(n.callee)&&n.callee.property.name!=='$emit')dependencies.add(n.callee.property.name);});
          const clone=t.cloneNode(source,true),body=[];
          for(const statement of source.body.body){body.push(lower(statement));
            if(statement===mutations[0].statement)body.push(t.isAssignmentExpression(statement.expression)
              ?recordCommit(mutations[0].field,statement.expression):commit(mutations[0].field));}
          clone.body=t.blockStatement(body);
          const text=compact(clone),proof={method:name,name,field:mutations[0].field,landed:false,
            contract:'source_owned_live_array_method_v11',
            proof:'exact_source_live_array_method_with_native_commits_v11',
            source_method_sha256:createHash('sha256').update(compact(source)).digest('hex'),
            target_body_utf8_offset:Buffer.byteLength(b.descriptor.script.content.slice(0,destination.body.start+1),'utf8'),
            target_body_sha256:createHash('sha256').update(b.descriptor.script.content.slice(destination.body.start+1,destination.body.end-1)).digest('hex'),
            mutation_kind:t.isAssignmentExpression(mutations[0].statement.expression)?'selected_record_leaf':'root_array_push',
            notification_contract:t.isAssignmentExpression(mutations[0].statement.expression)?'san_public_Data_fire_SET_v1':'same_reference_root_force_set_v1',
            scope:'proposal_only_source_internal_ordinary_array_without_source_observers',
            full_source_body_preserved:true,commit_before_following_source_effects:true,
            fresh_top_level_records_proven:true,cross_state_record_aliases_absent:true,
            shared_computed_record_views_absent:true,source_observers_absent:true,
            array_and_record_identity_preserved:true,arbitrary_external_observers_proven:false,
            reactive_commit_proven:false,covered_mutation_fields:[]};
          result.proofs.push(proof);
          for(const dependency of dependencies){const s=method(methods,dependency),d=method(target,dependency);
            if(reserved.has(dependency)||!s||!d||!closed(s)||compact(t.arrayExpression(s.params))!==compact(t.arrayExpression(d.params))||compact(lower(s.body))!==compact(d.body))throw Error('complete_dependency_not_matched');
            walk(s.body,n=>{
              if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)||t.isNewExpression(n)||t.isUnaryExpression(n,{operator:'delete'}))throw Error('source_dependency_mutation_unproven');
              if(t.isCallExpression(n)){
                const c=n.callee;
                if(own(c)&&c.property.name==='$emit')return;
                if(t.isMemberExpression(c)&&!c.computed&&(['map','filter'].includes(c.property.name)
                  ||t.isIdentifier(c.object,{name:'Object'})&&c.property.name==='assign'&&t.isObjectExpression(n.arguments[0])&&!n.arguments[0].properties.length))return;
                throw Error('source_dependency_call_unproven');
              }
            });
          }
          const landed=compact(destination)===text;
          Object.assign(proof,{landed,reactive_commit_proven:landed,covered_mutation_fields:landed?[mutations[0].field]:[]});
          if(!landed&&input.repair)edits.push({start:b.descriptor.script.loc.start.offset+destination.start,
            end:b.descriptor.script.loc.start.offset+destination.end,text});
        }catch(e){result.reviews.push({method:name,reason:e.message});}
      }
      for(const e of edits.sort((a,b)=>b.start-a.start))result.code=result.code.slice(0,e.start)+e.text+result.code.slice(e.end);
      if(edits.length){parser.parse(parse(result.code).descriptor.script.content,{sourceType:'unambiguous'});result.changes=['staged_source_owned_live_array_method_v11'];}
    }catch(e){result.reviews.push({reason:e.message});}
    return result;
  }
  return {run};
};
