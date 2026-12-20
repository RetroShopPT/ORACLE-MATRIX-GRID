from oracle_routing_v1.fusion13 import *
import unittest
END='http://127.0.0.1:8767'
def unavailable():raise HTTPError(END,503,'busy',{},None)
def success():return dict(model=MODEL,done=True,done_reason='stop',message=dict(content='OK'))
class Tests(unittest.TestCase):
    def send(self,http,ready=lambda:True,q='teste',mac=None):
        return dispatch(http,END,q,256,'quick',ready,mac,True,lambda s:False)
    def test_exact(self):
        for n in (8,16,32):
            self.assertIn(str(1<<n),exact(f'Quantas combinações distintas existem numa palavra de {n} bits?')['answer'])
        self.assertIn('65536',exact('Responde numa frase: quantos opcodes distintos de 16 bits existem no M68K, incluindo os ilegais?')['answer'])
    def test_exclude(self):
        for q in ('Quantos opcodes legais de 16 bits?', 'Quantos opcodes de 16 bits existem no M68K?', 'Quantos valores de 16 bits com sinal são positivos?'):
            self.assertIsNone(exact(q))
    def test_no_retry_timeout(self):
        calls=[]
        def slow(*a,**k):
            calls.append(1)
            raise TimeoutError()
        self.assertFalse(self.send(slow)['complete'])
        self.assertEqual(len(calls),1)
    def test_recover(self):
        ready=iter([False,True])
        self.assertEqual(self.send(lambda url,*a,**k:success() if url.startswith(CPU) else unavailable(),lambda:next(ready))['route'],'windows-turbo-fallback')
    def test_both_busy(self):
        self.assertEqual(self.send(lambda *a,**k:unavailable())['status'],'deferred')
    def test_flags(self):
        for f in 'XNZVC':
            self.assertIn('flag '+f,exact('Explica numa frase o que faz a flag '+f+' do CCR no M68K.')['answer'])
        self.assertIn('ADDX',exact('O que faz a flag Z do CCR no M68K?')['answer'])
        self.assertIsNone(exact('Qual é a flag Z do CCR no M68K depois de SUBX?'))
    def test_reject(self):
        bad=success()
        bad['message']['content']='Z indica overflow'
        self.assertFalse(self.send(lambda *a,**k:bad,q='CCR')['complete'])
    def test_partial(self):
        self.assertFalse(self.send(lambda *a,**k:dict(success(),done_reason='length'))['complete'])
    def test_parallel(self):
        both=threading.Barrier(2)
        def http(url,payload,timeout):
            both.wait(timeout=2)
            if url.startswith(CPU):time.sleep(0.03)
            if url.startswith(CPU):return success()
            self.assertEqual(payload['kind'],'review')
            self.assertNotIn('private',str(payload))
            return dict(protocol=13,job=payload['job'],state='suggestion',checks='check')
        self.assertEqual(self.send(http,q='private M68K',mac='https://peer')['peer']['checks'],'check')
    def test_deferred_peer(self):
        result=self.send(lambda url,*a,**k:success() if url.startswith(CPU) else unavailable(),q='arm64',mac='https://peer')
        self.assertTrue(result['complete'])
        self.assertIn(result['peer']['status'],('unavailable','deadline'))
if __name__=='__main__':unittest.main()
