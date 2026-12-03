from datetime import date
import unittest
import cycle_shadow as s

def packet(margins, cyclical=True):
    return {'cycle_evidence':cyclical, 'years':[
        dict(end=f'{2016+i}-09-30', filed=f'{2016+i}-11-01',
             sales=100+i, ebit=(100+i)*m/100) for i,m in enumerate(margins)]}

class CycleShadowTests(unittest.TestCase):
    def test_growth_does_not_decide_classification(self):
        secular=s.profile(packet([20]*11), date(2027,1,1))
        cycle=s.profile(packet([10,35,25,-20,12,25,11,30,-15,22,55]), date(2027,1,1))
        self.assertEqual(secular['kind'],'SECULAR')
        self.assertEqual(cycle['kind'],'CYCLICAL')
        self.assertAlmostEqual(cycle['normal_margin'],13.5)
        self.assertAlmostEqual(cycle['normalized_ebit'],14.85)
        self.assertAlmostEqual(cycle['position_pp'],41.5)

    def test_future_and_structural_break_not_mistaken_for_cycle(self):
        series=packet([10,35,25,-20,12,25,11,30,-15,22,55],False)
        p=s.profile(series,date(2025,9,30))
        self.assertEqual(p['kind'],'UNKNOWN')
        p=s.profile(series,date(2027,1,1))
        self.assertEqual(p['kind'],'REVIEW')
        self.assertNotIn('normalized_ebit',p)
        self.assertEqual(s.profile(packet([18]*11),date(2023,1,1),commodity=True)['kind'],'COMMODITY')

    def test_point_in_time_gap_fails_closed(self):
        d=packet([15]*11)
        del d['years'][7]
        self.assertEqual(s.profile(d,date(2027,1,1))['kind'],'UNKNOWN')

    def test_no_shadow_without_comparable_net_income_bridge(self):
        self.assertIsNone(s.pe_bridge(400,60,50,37.5,12.5, None))
        raw, normal=s.pe_bridge(400,60,50,37.5,12.5,20)
        self.assertAlmostEqual(raw,400/37.5)
        self.assertAlmostEqual(normal,400/7.5)

    def test_pilot_facts_and_ticker_not_growth_calls(self):
        actual=s.load()
        wkl=s.profile(actual['WKL'],date(2026,12,3))
        mu=s.profile(actual['MU'],date(2026,12,3))
        self.assertEqual((wkl['kind'],mu['kind']),('SECULAR','CYCLICAL'))
        self.assertAlmostEqual(wkl['dispersion_pp'],2.95,places=2)
        self.assertAlmostEqual(mu['normal_margin'],17.37,places=2)
        self.assertAlmostEqual(mu['margin'],74.59,places=2)

    def test_display_recalculates_only_the_pe_on_a_reconciled_packet(self):
        from datetime import datetime, timezone
        from test_opportunity import engine, row, spec
        current=row()
        current.update(cur='USD', quote_observed_at='2026-10-28T15:00:00+00:00')
        facts=current['dynamic_analysis']
        facts['financial_period']='2026-09-03'
        facts['metrics'].update(market_cap=300_000_000_000, valuation_pe=300_000/84_969)
        as_of=datetime(2026,10,28,16,tzinfo=timezone.utc)
        context=dict(regime='REFLATION',as_of=as_of,spec=spec())
        official=engine.OPPORTUNITY.assess(current,**context)
        compared=engine.cycle_comparison('MU',current,official,s.load(),regime='REFLATION')
        self.assertNotIn('cycle_shadow',official)
        self.assertEqual({k:v for k,v in compared.items() if k!='cycle_shadow'},official)
        self.assertEqual(compared['cycle_shadow']['status'],'SENSITIVITY')
        self.assertLess(compared['cycle_shadow']['score'],official['score'])
        self.assertEqual(engine.OPPORTUNITY.rank_order(compared,'MU'),
                         engine.OPPORTUNITY.rank_order(official,'MU'))
        html=engine.OPPORTUNITY_VIEW.detail('MU',compared)
        self.assertIn('Annual P/E / normalized P/E',html)
        self.assertIn('data-opportunity-field="cycle-valuation"',html)
        self.assertIn('Schattenscore',engine.i18n.localize(
            '<html lang="en"><body>'+html+'</body></html>','de'))
        missing=engine.cycle_comparison('MU',current,dict(official,financial_period='2026-06-30'),
                                        s.load(),regime='REFLATION')
        self.assertNotIn('score',missing['cycle_shadow'])
        alias=dict(official,financial_period='2026-08-31')
        self.assertNotIn('score',engine.cycle_comparison(
            'MU',current,alias,s.load(),regime='REFLATION')['cycle_shadow'])
        facts['inputs'].update(revenue=133188000000,operating_income=99340000000,net_income=84969000000)
        self.assertEqual(engine.cycle_comparison(
            'MU',current,alias,s.load(),regime='REFLATION')['cycle_shadow']['status'],'SENSITIVITY')
        stale=engine.cycle_comparison('MU',current,dict(official,withdrawn=True),s.load(),regime='REFLATION')
        self.assertNotIn('normalized_pe',stale['cycle_shadow'])

if __name__=='__main__': unittest.main()
