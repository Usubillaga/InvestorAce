import unittest
from datetime import date
from research_cycle_backtest import annuals, snapshot, price_window, SECTORS, cik_for, quotes, split_factor

def fact(s,e,fil,acc,val,**kw):
    return dict(start=s,end=e,filed=fil,accn=acc,val=val,form='10-K',**kw)

class PIT(unittest.TestCase):
    def feed(self):
        a,b='2023-01-01','2023-12-31'
        k='2024-02-20'
        return {'facts':{'us-gaap':{
            'RevenueFromContractWithCustomerExcludingAssessedTax':{'units':{'USD':[fact(a,b,k,'abc',100), fact(a,b,k,'bad',999)]}},
            'OperatingIncomeLoss':{'units':{'USD':[fact(a,b,k,'abc',10),fact(a,b,'2026-03-01','later',18),fact(a,b,k,'abc',10)]}}
        },'dei':{'EntityCommonStockSharesOutstanding':{'units':{'shares':[dict(end='2024-02-10',filed=k,accn='abc',val=5,form='10-K')]}}}}}
    def test_strict_cutoff_and_same_accession(self):
        rows=annuals(self.feed())
        self.assertIsNone(snapshot(rows,date(2024,2,20),1,include_current=True))
        s=snapshot(rows,date(2024,2,21),1,include_current=True)
        self.assertEqual((s['current']['operating'],s['current']['revenue'],s['current']['shares']),(10,100,5))
    def test_defensible_sample_threshold(self):
        self.assertIsNone(snapshot(annuals(self.feed()),date(2024,6,30),10))
    def test_signal_never_uses_same_day_execution(self):
        p={date(2020,6,29):(40,40),date(2020,6,30):(50,43),date(2020,7,1):(52,45),date(2021,7,1):(63,60)}
        self.assertEqual(price_window(p,date(2020,6,30)),(date(2020,6,30),date(2020,7,1),date(2021,7,1)))
    def test_known_peak_normalizes_raw_value(self):
        r=[dict(start=date(y,1,1),end=date(y,12,31),filed=date(y+1,2,1),accn=str(y),revenue=100,operating=30 if y==2020 else 10,shares=5) for y in range(2010,2021)]
        x=snapshot(r,date(2021,6,30),10)
        self.assertAlmostEqual(x['normalized_operating'],10)
        self.assertAlmostEqual(snapshot(r,date(2021,6,30),10,include_current=True)['normalized_operating'],12)
        self.assertAlmostEqual(x['current']['operating'],30)
    def test_near_identical_fiscal_periods_count_once(self):
        old={'start':date(2021,11,1),'end':date(2022,10,30),'filed':date(2022,12,10),
             'accn':'first','revenue':100,'operating':10,'shares':5}
        corrected=dict(old,start=date(2021,11,2),end=date(2022,10,31),
                       filed=date(2023,1,1),accn='revised',operating=12,shares=None)
        snapshot_ = snapshot([old,corrected],date(2023,6,30),1,include_current=True)
        self.assertEqual(snapshot_['current']['operating'],12)
        self.assertEqual(snapshot_['current']['shares'],5)
        self.assertIsNone(snapshot([old,corrected],date(2023,6,30),2))
    def test_mismatched_fiscal_segments_are_not_arbitrarily_merged(self):
        old={'start':date(2021,11,1),'end':date(2022,10,30),'filed':date(2022,12,10),
             'accn':'first','revenue':100,'operating':10,'shares':5}
        shifted=dict(old,start=date(2021,11,30),end=date(2022,11,30))
        self.assertIsNone(snapshot([old,shifted],date(2023,6,30),1,include_current=True))
    def test_frozen_universe(self):
        self.assertEqual(sum(map(len,SECTORS.values())),6)
        self.assertEqual(cik_for('MU'),723125)

    def test_splits_apply_only_after_cover_or_quote_date(self):
        self.assertEqual(split_factor('TSLA',date(2020,6,30)),15)
        self.assertEqual(split_factor('TSLA',date(2020,6,30),date(2020,8,31)),5)
        self.assertEqual(split_factor('TSLA',date(2022,8,25)),1)
        with self.assertRaisesRegex(ValueError,'split schedule'):
            quotes({'chart':{'result':[{'meta':dict(symbol='TSLA',currency='USD',
                                                   exchangeTimezoneName='America/New_York')}] }},'TSLA')
if __name__=='__main__': unittest.main()
