import copy
import math
import unittest
from scripts.common import DURATIONS,FACTORS,FORMAL_ORDER,STAGES,identifier,planned,target,validate_profile
from scripts.make_profile import make
from scripts.freeze_profile import confirmed_capacity


class ProfileTests(unittest.TestCase):
    def test_common_capacity_uses_only_repeated_observed_passes(self):
        passing=dict(desktop={10:['d1','d2'],20:['d3']},server={20:['s1','s2'],40:['s3']})
        capacity,highest=confirmed_capacity(passing)
        self.assertEqual(capacity,10)
        self.assertEqual(highest,dict(desktop=10,server=20))
        with self.assertRaises(ValueError):confirmed_capacity(dict(desktop={10:['same','same']},server={20:['s1','s2']}))
    def test_integral_and_rounding(self):
        for capacity in (1,10,50,101):
            rates=[max(1,math.floor(capacity*f+.5)) for f in FACTORS]
            p=make('pilot',1,10,1000,20)
            p.update(phase='formal',frozen=True,capacity=capacity,duration_s=300,start_rate=rates[0],
                     stages=[dict(name=n,duration_s=t,target=r) for n,t,r in zip(STAGES,DURATIONS,rates)],
                     freeze={k:('a'*40 if k=='commit' else {'test':True}) for k in
                             ('commit','source_hashes','hardware','software','pilot_evidence','protocol')})
            p['freeze']['protocol'] = dict(minimum_pairs=3,order=FORMAL_ORDER)
            validate_profile(p)
            previous=rates[0];area=0
            for t,r in zip(DURATIONS,rates):area+=(previous+r)*t/2;previous=r
            self.assertEqual(planned(p),area)
            self.assertAlmostEqual(sum(planned(p,t,t+10) for t in range(0,300,10)),area)
            broken=copy.deepcopy(p);broken['stages'][0]['duration_s']=29
            with self.assertRaises(ValueError):validate_profile(broken)
            broken=copy.deepcopy(p);broken['freeze']['protocol']['minimum_pairs']=5
            with self.assertRaisesRegex(ValueError,'three'):validate_profile(broken)

    def test_unsafe_profiles_and_identifiers(self):
        for rate,vus,cap,vu_cap in [(0,2,10,5),(11,2,10,5),(1,6,10,5),(1,0,10,5),(True,2,10,5)]:
            with self.assertRaises(ValueError):make('pilot',rate,vus,cap,vu_cap)
        with self.assertRaises(ValueError):validate_profile(dict(make('pilot',1,2,10,5),phase='formal'))
        for value in ('../escape','a;whoami','', 'a'*65):
            with self.assertRaises(ValueError):identifier(value)

    def test_local_targets(self):
        allowed=['192.168.56.101','192.168.56.102']
        self.assertEqual(target(allowed[0],allowed,'192.168.56.0/24'),'http://192.168.56.101:8000')
        with self.assertRaises(ValueError):target('192.168.56.103',allowed,'192.168.56.0/24')
        for other in ('x;whoami','8.8.8.8','192.168.1.102'):
            with self.assertRaises(ValueError):target(allowed[0],[allowed[0],other],'192.168.56.0/24')
        for ip in ('8.8.8.8','127.0.0.1','192.168.56.0','192.168.56.255','::1','192.168.056.101','https://example.com'):
            with self.subTest(ip=ip), self.assertRaises(ValueError):target(ip,[ip,allowed[1]],'192.168.56.0/24')
