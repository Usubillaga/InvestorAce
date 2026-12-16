import unittest
from datetime import datetime, timezone, timedelta
from credit_regime import snapshot, classify

class CreditTests(unittest.TestCase):
    def test_regimes(self):
        self.assertEqual(classify(-.736,.188,100,91),('neutral',True))
        self.assertEqual(classify(.5,.2,95,85),('off',False))
        self.assertEqual(classify(-1,-.2,15,20),('on',False))
        self.assertEqual(classify(.1,-.1,95,20),('neutral',False))

    def test_csv_lag_and_stale(self):
        cursor=datetime(2026,1,1,tzinfo=timezone.utc)
        rows=[]
        while len(rows)<273:
            if cursor.weekday()<5:
                rows.append(f'{cursor.date()},'+str(-.8 if len(rows)<272 else -.6))
            cursor+=timedelta(days=1)
        data='Date,Credit\n'+'\n'.join(rows)
        self.assertEqual(snapshot(data,cursor)['state'],'neutral')
        self.assertTrue(snapshot(data,cursor)['caution'])
        self.assertEqual(snapshot(data,cursor+timedelta(days=10))['state'],'unknown')

if __name__=='__main__': unittest.main()
