from pathlib import Path
p=Path(__file__).with_name('oracle_auto_gateway.py')
s=p.read_text(encoding='utf-8-sig')
def change(old,new):
    global s
    if s.count(old)!=1:raise ValueError(old)
    s=s.replace(old,new)
change('def route(b,q,n):','def route(b,q,n,handler=None,started=None):')
change('    # Existing Windows router',"""    if handler and b.get("stream") is True and not web_intent(web_q) and not pathlib.Path(__file__).with_name('TURBO_OFF').exists():
        import turbo5
        role=role_for(q)
        if turbo5.eligible(q,msgs,role):
            quick=[dict(msgs[0],content="Answer concisely in the user's language. Use European Portuguese for Portuguese. Never invent facts or sources."),*msgs[1:]]
            status=turbo5.stream(handler,b,quick,n,role,started,repetitive)
            if status:return None

    # Existing Windows router""")
change('answer,via,finish_reason=route(b,q,n)','result=route(b,q,n,self,started)\n            if result is None:return\n            answer,via,finish_reason=result')
compile(s,str(p),'exec')
p.with_name('candidate_turbo5.py').write_text(s,encoding='utf-8')
