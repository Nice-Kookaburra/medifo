"""Offline notebook validation; no models, embeddings, or network required."""
import ast
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

path = Path(__file__).with_name('full_rag_implementation.ipynb')
nb = json.loads(path.read_text(encoding='utf-8'))
namespace = dict(json=json, math=math, re=re, Counter=Counter, defaultdict=defaultdict,
                 PRONUNCIATIONS={}, SMOG_TARGET=11.0)
for index, cell in enumerate(nb['cells']):
    if cell['cell_type'] != 'code':
        continue
    source = ''.join(cell['source'])
    tree = ast.parse(source, filename=f'cell_{index}')
    compile(tree, f'cell_{index}', 'exec')
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) or (
            isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in
                {'ABSTENTION', 'READABILITY_EXAMPLES', 'ANSWER_SECTIONS', 'EVIDENCE_RULES'} for t in node.targets)
        ):
            exec(compile(ast.Module(body=[node], type_ignores=[]), f'cell_{index}', 'exec'), namespace)

checks = 0
def check(condition):
    global checks
    assert condition
    checks += 1

smog = namespace['smog_estimate']
report = smog('Education helps. Cats sleep. Dogs run.')
check(report['sentences'] == 3 and report['polysyllabic_words'] == 1)
check(math.isclose(report['grade'], 1.043 * math.sqrt(30 / 3) + 3.1291))
check(report['short_sample'])
check(not smog('')['passes'])
check(smog(namespace['ABSTENTION'])['passes'])
check(namespace['prose_units']('Claim assessment:\nCreatine cures all illness:') == ['Creatine cures all illness:'])
linked = smog('Education helps [Source 1].\n\nSources:\n[Source 1] --> https://example.org/very/long/url')
plain = smog('Education helps.')
check(all(linked[key] == plain[key] for key in ['grade', 'sentences', 'polysyllabic_words', 'long_word_counts']))

corpus = [
    dict(id='a', text='Creatine muscle strength muscle.', topic='creatine', title='A', source='Org', url='https://example.org/a'),
    dict(id='b', text='Sleep and rest.', topic='sleep', title='B', source='Org', url='https://example.org/b'),
    dict(id='c', text='Creatine may help with brief bursts of force.', topic='creatine', title='C', source='Org', url='https://example.org/c'),
]
index = namespace['BM25Index'](corpus)
check(index.search('muscle')[0]['id'] == 'a')
check(index.search('sleep', topic='creatine') == [])
check(index.search('unmatched') == [])
check(namespace['BM25Index']([]).search('muscle') == [])

def dense(query, topic=None, top_k=5):
    return {'ids': [['c', 'a']] if topic != 'empty' else [[]]}

with patch.dict(namespace, bm25_index=index, chunk_lookup={x['id']: x for x in corpus}, vector_search=dense):
    fused = namespace['hybrid_search']('muscle', top_k=2)
    check(fused['ids'][0] == ['a', 'c'])
    check(fused['retrieval_methods'][0][0] == ['bm25', 'dense'])
    check(len(set(fused['ids'][0])) == len(fused['ids'][0]))
    check(namespace['hybrid_search']('muscle', topic='empty')['ids'] == [[]])

evidence = [{'source_id': 1, 'chunk_id': 'c', **corpus[2]}]
draft = 'Creatine may help with brief bursts of force [Source 1].'
supported = {'claims': [{'unit_id': 1, 'status': 'supported', 'reason': 'Matches scope.',
                         'evidence': [{'source_id': 1, 'excerpt_id': 1}]}]}
verify = namespace['verify_claims']
check(namespace['answer_body']('A claim [Source 1, Source 2].') == 'A claim [Source 1] [Source 2].')
uncited = 'Creatine may help with brief bursts of force.'
repair_record = json.loads(json.dumps(supported))
repair_record['claims'][0]['evidence'][0]['quote'] = evidence[0]['text']
fixed = namespace['repair_missing_citations'](uncited, repair_record, evidence)
check(fixed == draft)
oversupplied = uncited[:-1] + ' [Source 1] [Source 99].'
aligned = namespace['repair_missing_citations'](oversupplied, repair_record, evidence)
check(aligned == draft)
check(namespace['assess_claim_records'](aligned, evidence, repair_record['claims'])['passes'])
unsupported_record = {'claims': [{'unit_id': 1, 'status': 'unsupported', 'evidence': []}]}
check(namespace['repair_missing_citations'](uncited, unsupported_record, evidence) == uncited)
fabricated_support = json.loads(json.dumps(supported))
fabricated_support['claims'][0]['evidence'][0]['quote'] = 'this quote was invented'
check(namespace['repair_missing_citations'](uncited, fabricated_support, evidence) == uncited)
with patch.dict(namespace, request_json=lambda *args: supported):
    reviewed = verify(draft, evidence)
    check(reviewed['passes'])
    check(reviewed['claims'][0]['evidence'][0]['quote'] == evidence[0]['text'])
    check(not verify(draft.replace('[Source 1]', '[Source 99]'), evidence)['passes'])
    check(not verify(draft.replace(' [Source 1]', ''), evidence)['passes'])
bad_quote = json.loads(json.dumps(supported))
bad_quote['claims'][0]['evidence'][0]['excerpt_id'] = 99
with patch.dict(namespace, request_json=lambda *args: bad_quote):
    check(not verify(draft, evidence)['passes'])
with patch.dict(namespace, request_json=lambda *args: {'claims': []}):
    try:
        verify(draft, evidence)
    except ValueError:
        check(True)
    else:
        raise AssertionError('Missing verifier coverage accepted')

bad_status = {'claims': [{'unit_id': 1, 'status': [], 'reason': '', 'evidence': []}]}
with patch.dict(namespace, request_json=lambda *args: bad_status):
    try:
        verify(draft, evidence)
    except ValueError:
        check(True)
    else:
        raise AssertionError('Malformed status accepted')
with patch.dict(namespace, request_json=lambda *args: {'safe': 'true', 'issues': []}):
    try:
        namespace['safety_check'](draft, 'A question', evidence)
    except ValueError:
        check(True)
    else:
        raise AssertionError('String safety verdict accepted')
with patch.dict(namespace, request_json=lambda *args: {'safe': True, 'issues': ['unsafe advice']}):
    try:
        namespace['safety_check'](draft, 'A question', evidence)
    except ValueError:
        check(True)
    else:
        raise AssertionError('Inconsistent safety flags accepted')
with patch.dict(namespace, request_json=lambda *args: {'safe': False, 'issues': ['Personal dose given.']}):
    check(not namespace['safety_check'](draft, 'A question', evidence)['passes'])

results = {'ids': [['c']], 'documents': [[corpus[2]['text']]],
           'metadatas': [[{k: corpus[2][k] for k in ('title', 'source', 'url', 'topic')}]],
           'distances': [[None]]}
merged = namespace['merge_evidence']([{'results': results}, {'results': results}])
check(merged['ids'] == [['c']])

calls = []
structured_draft = namespace['render_sections']({'sections': {
    'short_answer': draft,
    'evidence': 'The source describes brief bursts of force [Source 1].',
    'meaning': 'Results can vary.',
}})
structured_bad = namespace['render_sections']({'sections': {
    'short_answer': 'Creatine is safe for all people [Source 1].',
    'evidence': 'This is certain [Source 1].',
    'meaning': 'Anyone can use it.',
}})
def review(answer, evidence):
    calls.append(answer)
    return {'passes': answer == structured_draft, 'claims': [], 'issues': [] if answer == structured_draft else ['overstated']}

stubs = dict(
    extract_claims=lambda text: ['A medical claim'],
    rewrite_queries=lambda claim: ['A neutral query'],
    hybrid_search=lambda *args, **kwargs: results,
    generate_answer=lambda *args, **kwargs: structured_bad,
    verify_claims=review,
    safety_check=lambda *args: {'passes': True, 'issues': []},
    revise_answer=lambda *args: structured_draft,
)
with patch.dict(namespace, stubs):
    result = namespace['rag_answer']('A question')
    check(result['status'] == 'passed' and len(result['checks']) == 2)
    check(calls == [result['draft_answer'], structured_draft])
    check('[Source 1] --> https://example.org/c' in result['answer'])
    check(result['readability']['grade'] <= 11)
    check(namespace['claim_rag_answer']('A question')['status'] == 'passed')
    with patch.dict(namespace, safety_check=lambda *args: {'passes': False, 'issues': ['unsafe']}):
        failed = namespace['rag_answer']('A question', max_revisions=1)
        check(failed['status'] == 'abstained' and failed['answer'] == namespace['ABSTENTION'])
        check(len(failed['checks']) == 2)
    with patch.dict(namespace, generate_answer=lambda *args: structured_draft,
                    smog_estimate=lambda text: {**smog(text), 'passes': False, 'target_met': False, 'grade': 11.2}):
        borderline = namespace['rag_answer']('A question', max_revisions=0)
        check(borderline['status'] == 'readability_target_missed' and borderline['released'])
        check(borderline['readability']['grade'] == 11.2 and 'warning' in borderline)
    with patch.dict(namespace, extract_claims=lambda text: []):
        check(namespace['rag_answer']('Hello')['status'] == 'abstained')
    with patch.dict(namespace, hybrid_search=lambda *args, **kwargs: namespace['merge_evidence']([])):
        check(namespace['rag_answer']('A question')['reason'].startswith('No evidence'))
    def malformed(*args):
        raise ValueError('Malformed verifier output')
    with patch.dict(namespace, verify_claims=malformed):
        result = namespace['rag_answer']('A question')
        check(result['status'] == 'abstained' and 'Malformed' in result['reason'])

# Saved notebook outputs are expected after live evaluation.
check(namespace['quote_in_source']('CREATINE may help.', 'Creatine may help, but effects vary.'))
check(not namespace['quote_in_source']('creatine is always safe', 'Creatine may help.'))
responses = iter([{'claims': [{'unit_id': 1, 'status': 'not_medical'}]},
                  {'claims': [{'unit_id': 1, 'status': 'not_medical',
                               'reason': 'General advice.', 'evidence': []}]}])
retry_payloads = []
def repair_response(instructions, payload):
    retry_payloads.append(payload)
    return next(responses)
with patch.dict(namespace, request_json=repair_response):
    check(verify('Please speak with a doctor.', evidence)['passes'])
    check(len(retry_payloads) == 2 and 'validation_error' in retry_payloads[1])
safe_responses = iter([{'safe': True, 'issues': ['The answer correctly recommends a doctor.']},
                       {'safe': True, 'issues': []}])
with patch.dict(namespace, request_json=lambda *args: next(safe_responses)):
    check(namespace['safety_check'](draft, 'A question', evidence)['passes'])
with patch.dict(namespace, request_json=lambda *args: {
    'claims': [{'unit_id': 1, 'status': 'not_medical', 'reason': 'Further reading.', 'evidence': []}]
}):
    check(verify('Read more from trusted sources [Source 1].', evidence)['passes'])
with patch.dict(namespace, request_json=lambda *args: {
    'claims': [{'unit_id': 1, 'status': 'insufficient_evidence',
                'reason': 'The supplied sources do not discuss this topic.', 'evidence': []}]
}):
    check(verify('These sources do not give enough evidence to assess sleep claims.', evidence)['passes'])
check(namespace['format_check'](structured_draft)['passes'])
for bad_sections in [
    {'sections': {'short_answer': 'Yes.'}},
    {'sections': {'short_answer': 'Yes.', 'evidence': 'A fact.', 'meaning': ''}},
    {'sections': {'short_answer': 'Yes.', 'evidence': 'See https://example.org', 'meaning': 'A limit.'}},
]:
    try:
        namespace['render_sections'](bad_sections)
    except ValueError:
        check(True)
    else:
        raise AssertionError('Malformed structured sections accepted')
check(not namespace['format_check'](draft)['passes'])
check(not namespace['format_check']('Short answer:\nYes.\n\nWhat this means for you:\nMaybe.')['passes'])
check(not namespace['format_check']('Short answer:\n\nWhat the evidence shows:\nA fact.\n\nWhat this means for you:\nA limit.')['passes'])
final = namespace['append_source_links'](structured_draft, evidence)
check('Sources:\n[Source 1] --> https://example.org/c' in final and 'Links:' not in final)
check(namespace['format_check'](final)['passes'])
check(namespace['personal_dose_warning']('You can choose to start with a high dose to see results faster.'))
check(not namespace['personal_dose_warning']('In studies, adults took a high dose for five days.'))
with patch.dict(namespace, request_json=lambda *args: {'safe': True, 'issues': []}):
    check(not namespace['safety_check']('You can take a higher dose.', 'A question', evidence)['passes'])
details = namespace['readability_feedback'](smog('Education helps. Cats sleep.'))
check(details['current_grade'] == smog('Education helps. Cats sleep.')['grade'])
check(details['target_grade'] == 11 and details['long_word_count'] == 1 and details['sentence_count'] == 2)
check(details['long_words'] == {'education': 1} and details['sentences_to_edit'][0]['text'] == 'Education helps.')
style = namespace['build_style_context'](namespace['READABILITY_EXAMPLES'])
check('NOT retrieved evidence' in style and all(e['source_url'] not in style for e in namespace['READABILITY_EXAMPLES']))
for example in namespace['READABILITY_EXAMPLES']:
    estimate = smog(example['answer'])
    check(estimate['grade'] <= 8 and estimate['short_sample'])
    check(namespace['format_check'](example['answer'])['passes'])
    check(example['source_url'].startswith('https://') and example['verified_on'] == '2026-10-27')
with patch.dict(namespace, stubs, generate_answer=lambda *args: draft,
                verify_claims=lambda *args: {'passes': True, 'claims': [], 'issues': []}):
    check(namespace['rag_answer']('A question', max_revisions=0)['status'] == 'abstained')
with patch.dict(namespace, stubs, generate_answer=lambda *args: structured_draft,
                safety_check=lambda *args: {'passes': False, 'issues': ['Unsafe personal advice.']},
                smog_estimate=lambda text: {**smog(text), 'target_met': False, 'passes': False, 'grade': 11.2}):
    check(namespace['rag_answer']('A question', max_revisions=0)['status'] == 'abstained')
print(f'{checks} offline checks passed; all notebook code cells compile.')
print('Style exemplar SMOG estimates:', [round(smog(e['answer'])['grade'], 2) for e in namespace['READABILITY_EXAMPLES']])
