import json
import tempfile
import unittest
from pathlib import Path
import fleet
from unittest.mock import patch, Mock

def node(state):
    return dict(ports={'en8':state},cpu=10,gpu=None,ram=40,tasks=[0]*4,ts=100)

class Checks(unittest.TestCase):
    def test_signal(self):
        last=[None,None]
        links=[[1,'en8',2,'en8']]
        for other,expected in [(node('active'),'up'),(node('inactive'),'down'),(None,'unknown')]:
            view=fleet.build([node('active'),other],last,links)
            self.assertEqual(view['edges'][0][-1],expected)
            self.assertNotIn('ports',view['nodes'][0])
        self.assertFalse(view['nodes'][1]['online'])
        self.assertEqual(view['nodes'][1]['last'],100)
        self.assertNotIn('cpu',view['nodes'][1])
    def test_bad_measurement(self):
        good=node('active')
        self.assertTrue(fleet.valid(good))
        for prop in ('cpu','gpu','ram','ports','tasks'):
            partial=good.copy()
            partial.pop(prop)
            self.assertFalse(fleet.valid(partial))
        for n in ('3',True,-1,1.5,1000001,{},[]):
            self.assertFalse(fleet.valid(dict(good,tasks=[n,0,0,0])))
        for bad in [None,[],dict(good,cpu=101),dict(good,ports={'en1':[]}),dict(good,ram='10')]:
            self.assertFalse(fleet.valid(bad))
    def test_poll_isolation(self):
        responses=[Mock(stdout=x) for x in ('{}','bad json',json.dumps(node('active')))]
        with patch('fleet.subprocess.run',side_effect=responses):
            rows=[fleet.sample('local') for i in range(3)]
        self.assertEqual([False,False,True],[bool(r) for r in rows])
        self.assertEqual(fleet.build(rows,[None]*3,[])['nodes'][2]['cpu'],10)
    def test_input(self):
        with tempfile.TemporaryDirectory() as name:
            p=Path(name)/'test.json'
            for h in ['-V','abc;ls','host\n','a b','local']:
                p.write_text(json.dumps({'hosts':['local',h]}))
                with self.assertRaises(ValueError):fleet.config(p)
            p.write_text(json.dumps({'hosts':['local','studio-b'],'links':[[1,'en8',2,'en9']]}))
            self.assertEqual(len(fleet.config(p)[0]),2)
if __name__=='__main__':unittest.main()
