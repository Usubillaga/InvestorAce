import datetime as dt
import unittest

import congress_trades as c
import congress_view as v

HOUSE = """Filing ID #20038076
Name: Hon. Kevin Hern
Status: Member
State/District: OK01
ID Owner Asset Transaction
Type
Date Notification
Date
Amount Cap.
Gains >
$200?
JT ASML Holding N.V. - New York
Registry Shares (ASML) [ST]
S (partial) 12/15/2026 12/18/2026 $15,001 -
$50,000
F\x00\x00 S\x00\x00: New
S O: Hern Family Foundation
BOK Financial Corporation -
Common Stock (BOKF) [ST]
P 11/30/2026 12/18/2026 $1,001 - $15,000
F S: New
UnitedHealth Group Incorporated P 03/19/2026 04/07/2026 $1,001 - $15,000
ID Owner Asset Transaction
Type
Common Stock (UNH) [ST]
F S: New
"""

SENATE = """<table><tbody><tr> <td>1</td> <td> 11/25/2026 </td> <td>Spouse</td> <td> <a href="x">PANW</a> </td>
<td> Palo Alto Networks, Inc. <div class="text-muted"><em>Rate</em></div></td> <td>Stock</td> <td>Purchase</td>
<td>$15,001 - $50,000</td> <td>--</td> </tr><tr> <td>2</td> <td>11/20/2026</td> <td>Joint</td> <td> -- </td>
<td>Florida Bond</td> <td>Municipal Security</td> <td>Sale (Full)</td> <td>$1,001 - $15,000</td> <td>--</td></tr>
</tbody></table>"""


def report(rid, member, filed, trades, chamber='house'):
    return dict(id=rid, chamber=chamber, member=member, filed=filed, url='u/' + rid, status='ok', district='',
                trades=[dict(owner='self', asset=a, ticker=t, atype='ST', type=s, traded=d, notified='',
                             amount='$1,001 - $15,000', low=1001, high=15000) for t, s, d, a in trades])


class Parse(unittest.TestCase):
    def test_house(self):
        rows = c.parse_house(HOUSE)
        self.assertEqual([r['ticker'] for r in rows], ['ASML', 'BOKF', 'UNH'])
        self.assertEqual(rows[0]['type'], 'sell')
        self.assertEqual(rows[0]['owner'], 'joint')
        self.assertEqual((rows[0]['low'], rows[0]['high']), (15001, 50000))
        self.assertEqual(rows[1]['type'], 'buy')
        self.assertEqual(rows[1]['traded'], '2026-11-30')
        self.assertEqual(rows[2]['atype'], 'ST')  # the name continued after a page break

    def test_senate(self):
        rows = c.parse_senate(SENATE)
        self.assertEqual(rows[0]['ticker'], 'PANW')
        self.assertEqual(rows[0]['type'], 'buy')
        self.assertEqual(rows[0]['owner'], 'spouse')
        self.assertEqual(rows[0]['atype'], 'ST')
        self.assertEqual(rows[1]['ticker'], '')
        self.assertEqual(rows[1]['type'], 'sell')


class Flags(unittest.TestCase):
    today = dt.date(2026, 12, 24)

    def store(self):
        rows = [report('a', 'Ann', '2026-12-01', [('PANW', 'buy', '2026-11-10', 'Palo Alto')]),
                report('b', 'Bob', '2026-12-10', [('PANW', 'buy', '2026-11-30', 'Palo Alto')], 'senate'),
                report('c', 'Cid', '2026-12-10', [('KO', 'buy', '2026-10-01', 'Coca-Cola')]),
                report('d', 'Dee', '2026-12-12', [('KO', 'buy', '2026-11-20', 'Coca-Cola')]),       # 50 days apart
                report('e', 'Eve', '2026-12-05', [('LOW', 'sell', '2026-11-01', 'Lowe’s')]),
                report('f', 'Fay', '2026-12-06', [('LOW', 'sell', '2026-11-15', 'Lowe’s')]),
                report('g', 'Gus', '2026-12-06', [('LOW', 'buy', '2026-11-15', 'Lowe’s')])]
        return {r['id']: r for r in rows}

    def test_two_members_flag_and_sides_apart(self):
        found = c.flags(c.trades_of(self.store()), self.today)
        got = {(f['ticker'], f['side']): f for f in found}
        self.assertIn(('PANW', 'buy'), got)
        self.assertEqual(got[('PANW', 'buy')]['public'], '2026-12-10')   # when the second report came out
        self.assertEqual(got[('PANW', 'buy')]['chambers'], ['house', 'senate'])
        self.assertIn(('LOW', 'sell'), got)
        self.assertNotIn(('LOW', 'buy'), got)                            # one buyer only
        self.assertNotIn(('KO', 'buy'), got)                             # outside the 30-day window

    def test_managed_accounts_left_out(self):
        store = self.store()
        store['m'] = report('m', 'Bob', '2026-12-10', [('X%d' % i, 'buy', '2026-06-01', 'x') for i in range(300)])
        rows = c.trades_of(store)
        heavy = c.managed(rows, self.today)
        self.assertEqual(set(heavy), {'Bob'})
        self.assertNotIn('PANW', {f['ticker'] for f in c.flags(rows, self.today, skip=heavy)})

    def test_universe_proposals(self):
        data = c.summarize(self.store(), self.today, known={'LOW'}, proposed={})
        self.assertEqual(data['to_add'], ['PANW'])
        self.assertIn('PANW', data['proposed'])
        again = c.summarize(self.store(), self.today, known={'LOW'}, proposed=data['proposed'])
        self.assertEqual(again['to_add'], [])                            # never proposed twice
        self.assertEqual(c.yahoo('BRK.B'), 'BRK-B')

    def test_weekly_cap_counts_retry_runs(self):
        week = {'AAA': (self.today - dt.timedelta(days=1)).isoformat(),
                'BBB': (self.today - dt.timedelta(days=2)).isoformat(),
                'CCC': (self.today - dt.timedelta(days=1)).isoformat()}
        data = c.summarize(self.store(), self.today, known={'LOW'}, proposed=week)
        self.assertEqual(data['to_add'], [])                             # three already this week
        old = {k: '2026-01-01' for k in week}
        self.assertEqual(c.summarize(self.store(), self.today, known={'LOW'}, proposed=old)['to_add'], ['PANW'])


class Members(unittest.TestCase):
    def test_old_district_falls_back_to_last_name(self):
        r = dict(state='GA', committees=[], party='Republican', last='mccormick')
        d = dict(state='GA', committees=['Armed Services'], party='Democrat', last='mcbath')
        house = {'GA07': r, 'GA06': d, 'by_last': {'mccormick': [r], 'mcbath': [d]}}
        report = dict(chamber='house', district='GA07', member='Lucia Kay Ms McBath')
        self.assertEqual(c.who(report, house, {})['party'], 'Democrat')
        report = dict(chamber='house', district='GA07', member='Rich Mr McCormick')
        self.assertEqual(c.who(report, house, {})['party'], 'Republican')

class Senate(unittest.TestCase):
    def setUp(self):
        self.saved = (c.senate_opener, c.senate_index, c.senate_report, c.house_index, c.sleep, c.time.sleep)
        c.house_index = lambda year: []
        c.senate_opener = lambda: (None, None)
        c.sleep = c.time.sleep = lambda s: None
        self.rows = [dict(id='S%d' % i, kind='ptr') for i in range(4)]
        c.senate_index = lambda start, opener, jar: [dict(r) for r in self.rows]

    def tearDown(self):
        (c.senate_opener, c.senate_index, c.senate_report, c.house_index, c.sleep, c.time.sleep) = self.saved

    def test_refusal_pauses_and_resumes(self):
        calls = []
        def report(row, opener):
            calls.append(row['id'])
            if len(calls) in (2, 3):
                raise OSError('HTTP Error 403: Forbidden')
            return 'ok', []
        c.senate_report = report
        store = {}
        added, problems = c.update(store, dt.date(2026, 12, 26), log=lambda *a: None)
        self.assertEqual((added, problems), (4, []))                     # two refusals, then all four read
        self.assertFalse(c.senate_incomplete(problems))

    def test_lasting_refusal_is_reported(self):
        def report(row, opener):
            if row['id'] != 'S0':
                raise OSError('HTTP Error 403: Forbidden')
            return 'ok', []
        c.senate_report = report
        store = {}
        added, problems = c.update(store, dt.date(2026, 12, 26), log=lambda *a: None)
        self.assertEqual(added, 1)
        self.assertTrue(c.senate_incomplete(problems))
        self.assertIn('3 of 4', problems[0])


class View(unittest.TestCase):
    def test_pages_and_tab_first(self):
        data = c.summarize(Flags().store(), Flags.today, known=set(), proposed={})
        data['generated'] = 'now'
        for lang in ('en', 'de', 'es'):
            page = v.render(data, lang)
            self.assertIn('PANW', page)
            self.assertIn('InvestorAce™', page)
            self.assertIn('5 U.S.C. 13107', page)
        home = '<nav data-dashboard-nav class="x"><a href="trend-bot.html">T</a></nav>'
        once = v.embed(home, 'es')
        self.assertTrue(once.index('congress.es.html') < once.index('trend-bot.html'))
        self.assertEqual(v.embed(once, 'es'), once)
        self.assertIn('Aún sin lectura', v.render(None, 'es'))


if __name__ == '__main__':
    unittest.main()
