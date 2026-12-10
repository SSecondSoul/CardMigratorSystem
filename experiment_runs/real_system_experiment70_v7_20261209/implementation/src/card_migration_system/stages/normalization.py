"""Bounded composition of existing source-proven rules. No model or acceptance.

The raw model response remains immutable. The graph's normal candidate retest
and regression gate still decide whether the composed proposal can replace its
accepted parent. A malformed script never enters semantic analyzers.
"""
from hashlib import sha256

MAX_PASSES = 3


def normalize_proposal(settings, checks, browser, source, code, ssm, evaluation, *, prefer_runtime_recovery=True):
    original = code
    trace = []
    seen = {sha256(code.encode()).hexdigest()}
    # Do not conflate a proven startup recovery with unrelated template edits.
    # The graph retests this exact existing rule proposal first; its ordinary
    # gate still retains structure failures and rejects other new diagnostics.
    if (prefer_runtime_recovery and evaluation.get('dimensions',{}).get('compile_runtime')=='fail'
            and evaluation.get('syntax',{}).get('status')!='fail'
            and any(d.get('code')=='missing_prop_defaults' for d in evaluation.get('diagnostics',[]))):
        recovered=checks(settings.repository_root,'prop_defaults',source=source,code=code,ssm=ssm)
        allowed={'restored_source_parent_prop_schema','restored_source_parent_prop_defaults'}
        if (recovered and not recovered.get('error') and isinstance(recovered.get('code'),str)
                and recovered['code']!=code and 'restored_source_parent_prop_defaults' in recovered.get('changes',[])
                and not set(recovered['changes'])-allowed):
            return {'code':recovered['code'],'changes':recovered['changes'],'model_calls':0,
                    'stop':'source_defaults_runtime_recovery_first','passes':[{'pass':1,
                        'before_sha256':sha256(code.encode()).hexdigest(),
                        'after_sha256':sha256(recovered['code'].encode()).hexdigest(),
                        'semantic_checks_ran':True,'analysis':'source_parent_prop_ast',
                        'changes':recovered['changes']}]}
    if (prefer_runtime_recovery and evaluation.get('dimensions',{}).get('compile_runtime')=='fail'
            and evaluation.get('syntax',{}).get('status')!='fail'
            and any(d.get('code')=='source_data_initialization_phase_not_landed' for d in evaluation.get('diagnostics',[]))):
        recovered=checks(settings.repository_root,'data_initialization',source=source,code=code,ssm=ssm)
        if (recovered and not recovered.get('error') and isinstance(recovered.get('code'),str)
                and recovered['code']!=code
                and recovered.get('changes')==['restored_source_pure_prop_data_initialization_phase']):
            return {'code':recovered['code'],'changes':recovered['changes'],'model_calls':0,
                    'stop':'source_data_initialization_runtime_recovery_first','passes':[{'pass':1,
                        'before_sha256':sha256(code.encode()).hexdigest(),
                        'after_sha256':sha256(recovered['code'].encode()).hexdigest(),
                        'semantic_checks_ran':True,'analysis':'source_pure_prop_data_initialization_ast',
                        'changes':recovered['changes']}]}
    observations = [d for d in evaluation.get('diagnostics', [])
                    if d.get('code', '').startswith(('rendered_', 'template_structure', 'dom_'))]
    visual = [] if evaluation.get('dimensions', {}).get('visual') in (None, 'pass', 'not_run') else [
        {'code': 'visual_mismatch', 'details': {k: evaluation[k] for k in
         ('ui_restoration', 'different_pixel_ratio', 'styles', 'interaction') if k in evaluation}}]
    def finish(result):
        # Scope compilation is a final code-emission phase, not input to the
        # preceding source-binding proofs or an extra semantic retry round.
        if hasattr(browser,'normalize_styles') and result['stop']!='rule_cycle_original_retained':
            styles=browser.normalize_styles(source,result['code'])
            if styles['code']!=result['code'] and styles['after']['status']=='pass':
                phase=('render_artifact_finalization' if any(c.get('rule')=='source_single_keyed_child_v40'
                    for c in styles['changes'] if isinstance(c,dict)) else 'style_ownership_finalization')
                result['passes'].append({'phase':phase,
                    'before_sha256':sha256(result['code'].encode()).hexdigest(),
                    'after_sha256':sha256(styles['code'].encode()).hexdigest(),
                    'semantic_checks_ran':False,'changes':styles['changes']})
                result['code']=styles['code'];result['changes'].extend(styles['changes'])
        # Keyed render emission may add a computed slot. Bind the owned runtime
        # only AFTER those existing transformations, so complete regeneration
        # includes the actual final template and getter inventory. The owner
        # compiler preserves scoped CSS/template literals; no later mutation of
        # the verified header is allowed here.
        if hasattr(browser,'normalize_owned') and result['stop']!='rule_cycle_original_retained':
            owned=browser.normalize_owned(source,result['code'])
            if owned.get('changed'):
                result['passes'].append({'phase':'source_native_identity_owner_repair',
                    'before_sha256':sha256(result['code'].encode()).hexdigest(),
                    'after_sha256':sha256(owned['code'].encode()).hexdigest(),
                    'semantic_checks_ran':True,'changes':owned['changes'],'proof':owned['proof']})
                result['code']=owned['code'];result['changes'].extend(owned['changes'])
        return result
    for number in range(MAX_PASSES):
        before = code
        changes = []
        if hasattr(browser, 'syntax'):
            options={'normalize':True}
            if hasattr(browser,'normalize_styles'):options['finalize_styles']=False
            syntax = browser.syntax(source, code, **options)
            code = syntax['code']
            changes.extend(syntax['changes'])
            inspected = syntax.get('after') or browser.syntax(source, code)
            parsed = inspected['status'] == 'pass'
        else:
            parsed = evaluation.get('syntax', {}).get('status') != 'fail'
        if parsed:
            static = checks(settings.repository_root, 'validate', source=source, code=code, ssm=ssm)
            rule = checks(settings.repository_root, 'rules', source=source, code=code, ssm=ssm,
                          errors=static['validation_errors'] + observations, visual_errors=visual)
            code = rule['code']
            changes.extend(rule['changes'])
        before_sha, after_sha = (sha256(text.encode()).hexdigest() for text in (before, code))
        trace.append({'pass': number + 1, 'before_sha256': before_sha, 'after_sha256': after_sha,
                      'semantic_checks_ran': parsed, 'changes': changes})
        if code == before:
            return finish({'code': code, 'changes': [c for p in trace for c in p['changes']],
                    'passes': trace, 'stop': 'fixed_point', 'model_calls': 0})
        if after_sha in seen:
            # An incompatible rule cycle is evidence, never an accepted repair.
            return {'code': original, 'changes': [], 'passes': trace,
                    'stop': 'rule_cycle_original_retained', 'model_calls': 0}
        seen.add(after_sha)
    return finish({'code': code, 'changes': [c for p in trace for c in p['changes']],
            'passes': trace, 'stop': 'bounded_pass_limit', 'model_calls': 0})
