from install_teacher41 import install
import curriculum41

def patch(s):
    s=s.replace('def plan_index(i,expand=True):','import curriculum41\ndef plan_index(i,expand=True):\n    if expand and type(i) is int and i>=36:return curriculum41.plan(i)')
    a=s.index('    data=generation_bank(generation);')
    b=s.index('    practice_replay_ids=[]',a)
    legacy='\n'.join('    '+line for line in s[a:b].splitlines())
    s=s[:a]+'''    if generation>=1:
        fingerprint,b=curriculum41.batch41(generation,shard,domain)
        train_shards=[shard]
    else:
'''+legacy+'\n'+s[b:]
    s=s.replace('if type(g) is not int or not 0<=g<GENERATIONS:continue','if type(g) is not int or g!=generation:continue')
    s=s.replace('epochs=2 if shard is not None else 1','epochs=2 if shard is not None and generation==0 else 1')
    s=s.replace('disjoint_finite_generation_rotating_holdouts','v41_disjoint_numeric_traces')
    assert 'curriculum41.plan(i)' in s and 'g!=generation' in s
    return s
if __name__=='__main__':
    curriculum41.generate(1)
    install('specialist_worker_v1.py','9c44a4c167d8af8c6feece306c7ef0506f61144bcb49e600f3526bae1f2eef37',patch)
