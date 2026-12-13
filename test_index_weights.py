"""Index leaders by weight with Weinstein stage (no network)."""
import unittest

import pandas as pd

import index_weights as iw


def closes(start, step, weeks=60):
    days = pd.bdate_range('2025-10-01', periods=weeks * 5)
    return pd.Series([start + step * i for i in range(len(days))], index=days)


class Symbols(unittest.TestCase):
    def test_yahoo_symbols(self):
        self.assertEqual(iw.yahoo_symbol('BRK.B'), 'BRK-B')
        self.assertEqual(iw.yahoo_symbol('aapl'), 'AAPL')
        self.assertEqual(iw.yahoo_symbol('SAP.DE', 'DE'), 'SAP.DE')
        self.assertEqual(iw.yahoo_symbol('005930', 'KR'), '005930.KS')
        self.assertEqual(iw.yahoo_symbol('600519', 'CN'), '600519.SS')
        self.assertEqual(iw.yahoo_symbol('300750', 'CN'), '300750.SZ')
        self.assertEqual(iw.yahoo_symbol('700', 'CN'), '0700.HK')
        self.assertEqual(iw.yahoo_symbol('7203', 'JP'), '7203.T')
        self.assertEqual(iw.yahoo_symbol('RELIANCE', 'IN'), 'RELIANCE.NS')
        self.assertEqual(iw.yahoo_symbol('INFY.NS', 'IN'), 'INFY.NS')

    def test_tradingview_symbols(self):
        self.assertEqual(iw.tradingview_symbol('SAP.DE'), 'XETR:SAP')
        self.assertEqual(iw.tradingview_symbol('0700.HK'), 'HKEX:700')
        self.assertEqual(iw.tradingview_symbol('005930.KS'), 'KRX:005930')
        self.assertEqual(iw.tradingview_symbol('600519.SS'), 'SSE:600519')
        self.assertEqual(iw.tradingview_symbol('7203.T'), 'TSE:7203')
        self.assertEqual(iw.tradingview_symbol('RELIANCE.NS'), 'NSE:RELIANCE')
        self.assertIsNone(iw.tradingview_symbol('AAPL'))
        self.assertIsNone(iw.tradingview_symbol('BRK-B'))


class Build(unittest.TestCase):
    def test_weights_stages_and_fallback_fund(self):
        holdings = {'SPY': [('AAPL', 0.08, 'Apple'), ('NVDA', 0.06, 'Nvidia')],
                    'EXS1.DE': [], 'DAX': [('SAP.DE', 0.12, 'SAP')]}

        def fetch_holdings(fund):
            if fund == 'IWM':
                raise RuntimeError('down')
            return holdings.get(fund, [])

        series = {'AAPL': closes(100, 0.2), 'NVDA': closes(200, -0.3), 'SAP.DE': closes(150, 0.1)}
        data = iw.build(fetch_holdings, lambda symbols: {s: series[s] for s in symbols if s in series})
        by = {ix['index']: ix for ix in data['indexes']}
        spx = by['S&P 500']
        self.assertEqual(spx['fund'], 'SPY')
        self.assertEqual([m['symbol'] for m in spx['members']], ['AAPL', 'NVDA'])
        self.assertEqual([m['stage'] for m in spx['members']], [2, 4])
        self.assertGreater(spx['members'][0]['sma40_gap_pct'], 0)
        self.assertEqual(by['DAX']['fund'], 'DAX')                  # first fund empty -> fallback
        self.assertEqual(by['DAX']['members'][0]['tradingview'], 'XETR:SAP')
        self.assertEqual(by['Russell 2000']['members'], [])
        self.assertTrue(any('IWM' in e and 'down' in e for e in data['errors']))

    def test_cash_positions_are_dropped(self):
        rows = [('HDFCBANK', 0.07, 'HDFC Bank Ltd'), ('XTSLA', 0.025, 'BlackRock Cash Funds Treasury SL Agency')]
        fund, kept, _ = iw.holdings_for(('INDA',), 'IN', lambda f: rows)
        self.assertEqual([r[0] for r in kept], ['HDFCBANK.NS'])

    def test_short_history_gets_no_stage(self):
        data = iw.build(lambda f: [('NEW', 0.1, 'New')] if f == 'SPY' else [],
                        lambda symbols: {'NEW': closes(10, 0.1, weeks=20)})
        member = data['indexes'][0]['members'][0]
        self.assertIsNone(member['stage'])
        self.assertIn('keine Stufe', iw.render_html(data))

    def test_render_lists_every_index(self):
        data = iw.build(lambda f: [], lambda s: {})
        html = iw.render_html(data)
        for index, _, _ in iw.INDEXES:
            self.assertIn(index.replace('&', '&amp;'), html)


if __name__ == '__main__':
    unittest.main()
