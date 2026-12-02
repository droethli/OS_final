import copy
import unittest
from application.app import app,CATALOG


class ApplicationTests(unittest.TestCase):
    def setUp(self):self.client=app.test_client()

    def test_fixed_contract(self):
        home=self.client.get('/')
        self.assertEqual(home.status_code,200)
        self.assertIn(CATALOG['marker'],home.text)
        self.assertIn(CATALOG['title'],home.text)
        self.assertEqual(self.client.get('/product').json,CATALOG)
        self.assertEqual(self.client.get('/availability').json,dict(sku=CATALOG['sku'],available=True))
        self.assertEqual(self.client.get('/health').json,dict(status='ok'))
        body=dict(session_id='fixture_0',sku=CATALOG['sku'],quantity=1)
        expected=dict(body,quoted_total_cents=2400,currency='USD',simulated=True)
        for _ in range(3):self.assertEqual(self.client.post('/reserve',json=body).json,expected)
        self.assertTrue(self.client.get('/availability').json['available'])

    def test_invalid_inputs(self):
        valid=dict(session_id='fixture',sku=CATALOG['sku'],quantity=1)
        bad=[None,[],{},'text',dict(valid,extra=True)]
        for field,values in [('session_id',['', 'x'*121,'a b','../x',4]),
                             ('sku',['wrong',None,4]),('quantity',[0,2,-1,True,1.,'1',None])]:
            for value in values:
                body=copy.copy(valid);body[field]=value;bad.append(body)
        for body in bad:
            with self.subTest(body=body):self.assertEqual(self.client.post('/reserve',json=body).status_code,400)
        self.assertEqual(self.client.post('/reserve',data='{bad',content_type='application/json').status_code,400)
        self.assertEqual(self.client.post('/reserve',data='text').status_code,400)
        self.assertEqual(self.client.post('/reserve',data='x'*2049,content_type='application/json').status_code,400)
        self.assertEqual(self.client.get('/reserve').status_code,405)
