import copy
import random
import unittest
from types import SimpleNamespace
from exact_low_byte_route import PREFIX, answer, wrap

Q=PREFIX+"0xFFFFFFFF?"
def body(q=Q, **kw):
    return dict(model="auto", messages=[dict(role="user",content=q)],
                max_tokens=16, stream=False, **kw)

class RouteTests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.enabled=True
        def fallback(*args):
            self.calls.append(args)
            return "fallback", "sentinel", "stop"
        self.gateway=SimpleNamespace(MODE="windows",AUTO="auto",route=fallback)
        self.route=wrap(self.gateway,lambda:self.enabled)
    def test_exact(self):
        rng=random.Random(3107)
        for word in [0,1,127,128,255,256,2**32-1]+[rng.randrange(2**32) for _ in range(2048)]:
            for literal in (str(word),f"0x{word:08X}"):
                q=PREFIX+literal+"?"
                self.assertEqual(self.route(body(q),q,16),(str(word%256),"verified-knowledge","stop"))
        self.assertEqual(self.calls,[])
    def test_ambiguity(self):
        for text in ("-1","+1","00","0x01","0XFFFFFFFF","0xffffffff","4294967296",
                     "42949672960","3.0","1 + 2","１２３","1e3"," 1","1 ","1? Explain","1?\n"):
            q=PREFIX+text+"?"
            self.assertIsNone(answer(q))
            self.assertEqual(self.route(body(q),q,16)[0],"fallback")
    def test_request_controls(self):
        cases=[]
        for key,value in (("model","expert"),("max_tokens",0),("max_tokens",True),("max_tokens",513),
                          ("max_tokens",15),("stream",1),("temperature",0),("tools",[]),
                          ("max_completion_tokens",16),("response_format",{}),("stop",[])):
            b=body();b[key]=value;cases.append(b)
        for messages in ([{"role":"system","content":"JSON"},body()["messages"][0]],
                         body()["messages"]*2,[{"role":"user","content":Q,"name":"x"}],
                         [{"role":"user","content":"different"}],None):
            b=body();b["messages"]=messages;cases.append(b)
        for b in cases:
            before=copy.deepcopy(b); handler=object(); started=object()
            self.assertEqual(self.route(b,Q,16,handler,started)[0],"fallback")
            self.assertEqual(self.calls[-1],(b,Q,16,handler,started))
            self.assertEqual(b,before)
    def test_pause_node_budget_stream(self):
        self.enabled=False
        self.assertEqual(self.route(body(),Q,16)[0],"fallback")
        self.enabled=True;self.gateway.MODE="mac"
        self.assertEqual(self.route(body(),Q,16)[0],"fallback")
        self.gateway.MODE="windows"
        for n in (False,0,15,513):
            self.assertEqual(self.route(body(),Q,n)[0],"fallback")
        b=body();b["stream"]=True
        self.assertEqual(self.route(b,Q,16)[0],"255")
        b=body(); del b["max_tokens"]
        self.assertEqual(self.route(b,Q,16)[0],"fallback")
if __name__=="__main__":unittest.main()
