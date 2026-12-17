import unittest
from grid_peer_probe import select_peer,summarize
class TestPeerProbe(unittest.TestCase):
    def test_one(self):
        self.assertEqual(select_peer({"Peer":{"x":{"OS":"windows","Online":True,"TailscaleIPs":["100.70.1.1"]}}}),(1,"100.70.1.1"))
    def test_multiple(self):
        d={"OS":"windows","Online":True,"TailscaleIPs":["100.70.1.1"]}
        self.assertEqual(select_peer({"Peer":{"x":d,"y":d}}),(2,None))
    def test_offline(self):
        self.assertEqual(select_peer({"Peer":{"x":{"OS":"windows","Online":False}}}),(0,None))
    def test_outside_network(self):
        self.assertEqual(select_peer({"Peer":{"x":{"OS":"windows","Online":True,"TailscaleIPs":["8.8.8.8"]}}}),(1,None))
    def test_no_private_output(self):
        d=summarize(1,"pong from testname (100.70.1.1) via 192.0.2.1:123 in 2ms",0)
        self.assertTrue(d["direct_observed"]);self.assertNotIn("100.70",str(d));self.assertFalse(d["worker_validated"])
    def test_relay(self):
        d=summarize(1,"pong from host via DERP(lis) in 4ms",0)
        self.assertTrue(d["relay_observed"]);self.assertFalse(d["direct_observed"])
if __name__=="__main__":unittest.main()
