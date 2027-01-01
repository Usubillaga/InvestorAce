#!/usr/bin/env python3
"""
INVESTORACE &middot; SCORECARD ENGINE &middot; v15.2-framework  (producer cushion withdrawn: volume growth is not a cash-flow rate)  (sanity-band fix, self-healing ranges)  (regime classifier + score fallback + bootstrap diagnostics)
Corrected build. Fixes marked [FIX n].

RUN:  python engine.py          -> writes index.html + history/YYYY-MM-DD.json
DEPLOY: GitHub Actions cron -> commit index.html -> GitHub Pages.
"""
import warnings as _w
_w.filterwarnings('ignore')          # [FIX] yfinance emits a Pandas4Warning per
import copy, json, os, sys, math, hashlib  # fetch; 200 lines of them buried the real
                                     # traceback and made the failure unreadable
from datetime import datetime, timezone
from pathlib import Path
from html import escape
from urllib.parse import urlsplit, quote as urlquote
from low_radar_data import quote_fields
import alpaca_probe as ALPACA
import evidence as EVIDENCE
import assessment as ASSESSMENT
import source_review as SOURCE_REVIEW
import timing as TIMING
import decision_view as DECISION_VIEW
import dashboard_view as DASHBOARD_VIEW
import opportunity as OPPORTUNITY
import opportunity_view as OPPORTUNITY_VIEW
import card_override as CARD_OVERRIDE
import cycle_shadow as CYCLE_SHADOW
import current_shadow as CURRENT_SHADOW
import earnings_view as EARNINGS_VIEW
import valuation_map as VALUATION_MAP
import sec_quarters as SEC_QUARTERS

import market_pulse as MARKET_PULSE
import war_scenario as WAR
import signal_checks as SIGNAL_CHECKS
from company_reports import pdf_urls
import i18n
from integrity import (atomic_text, atomic_json, finite_number, positive_number,
                       numeric_input_faults, risk_free_faults, clamp_saturation_faults)
from framework_view import framework_panel, assessment_panel
from portfolio import construct as construct_portfolio
import yfinance as yf
import wacc as WACC
import epv as EPV
import live_analysis as LIVE_ANALYSIS
from forward import run as forward_run, freeze_cohorts
from macro import sector_performance, SECTOR_TO_ENGINE, read_macro

# US filers: SEC 10-Q/10-K XBRL is the primary source of statement inputs; Yahoo stays for quotes and for
# non-US listings, and fills in only where the SEC window is older or incomplete (user's request, 10 Dec 2026).
SEC_PRIMARY = True

CASH_PCT = 50.0      # uninvested, so weights should sum to 100 - this

W = {'g':.15,'p':.20,'c':.15,'b':.15,'v':.10,'pr':.15,'r':.05,'d':.05}
BANDS = [(3.50,'SELL','p-sell'), (5.50,'HOLD NEG','p-hneg'), (7.00,'HOLD POS','p-hpos'),
         (8.50,'BUY','p-buy'), (999,'STRONG BUY','p-sbuy')]

# [FIX 2] ENGI.PA is ENGIE (French utility). Enagas is ENG.MC (Madrid).
#         Same class of error as SAN.MC/Banco Santander. A wrong ticker returns a
#         plausible price and nothing flags it -- which is why every priced row
#         now carries a sanity band.
# [FIX 3] ENB on NYSE quotes USD. The NGV of C$78.67 is CAD -> use ENB.TO.
# [FIX 4] IBST is IBST.L and London quotes pence (GBp), not GBP.
DATA = {
'ADBE': dict(name='Adobe', yf='ADBE',   fcf=9100,   shares=425.0,  r=.080, cur='USD', deliver=10.5, deliver_basis='OPERATING_PROXY', dl='ARR organic',      sub=None,                    pr=8.5, dil=9.5, clock='CONC', ins='MIXED',       held=False, sector='Software',      built='back-solved', sanity=(150,900), score_fixed=7.88, trap=True),
'ASML': dict(yf='ASML.AS', fcf=10000, shares=383.0, r=.080, cur='EUR',
    deliver=36.22184876007506, deliver_basis='REVENUE_PROXY',
    dl='FY26 revenue guidance midpoint vs FY25 (2026-10-14)',
    sub=(9.5,9.5,5.5,7.5,4.5,8.0), pr=4.5, dil=8.0,
    clock='CONC', ins='NOT CHECKED', held=False, sector='Semis', built='est',
    sanity=(300,1600),
    # Guidance is a dated revenue proxy. It does not establish a period or
    # normalization contract for the separate, retained EUR10bn FCF estimate.
    deliver_reconciliation=dict(
        guidance_low=44000, guidance_high=45000, baseline_revenue=32667.3,
        period='FY2026 vs FY2025', unit='EUR million', published_at='2026-10-14',
        source_url='https://investor.asml.com/news-releases/news-release-details/asml-reports-eu11.7-billion-total-net-sales-and-eu5.0-billion-net-income-q3-2026',
        baseline_source_url='https://www.investor.asml.com/static-files/f98553ea-bc52-49ed-ada0-8513a8a6fde5'),
    # Issuer-defined reported FCF includes intangible purchases. These are
    # comparison data, not an automatic substitution for sustainable cash flow.
    reported_cash_flow=dict(
        basis='OCF_MINUS_PPE_AND_INTANGIBLES', unit='EUR million',
        period='TTM to 2026-09-27', published_at='2026-10-14',
        fy2025=dict(ocf=12658.5, ppe_purchases=1573.6, intangible_purchases=57.6),
        ytd2025_9m=dict(ocf=1248.2, ppe_purchases=1125.7, intangible_purchases=35.1),
        ytd2026_9m=dict(ocf=11315.0, ppe_purchases=1115.1, intangible_purchases=140.4),
        ttm_fcf=20999.4,
        sources=[
            dict(url='https://www.investor.asml.com/static-files/f98553ea-bc52-49ed-ada0-8513a8a6fde5',
                 period='FY2025', printed_pages=[53,57]),
            dict(url='https://investor.asml.com/static-files/d310262b-d037-485d-83b5-92c93cc462f0',
                 period='9M2026 and 9M2025', printed_page=5)]),
    normalization_status='REVIEW_REQUIRED',
    boot_note='2026-10-14: FY26 revenue guide EUR44-45bn vs FY25 EUR32,667.3m; '
              'midpoint growth 36.22% is a revenue proxy, not cash-flow-per-share growth. '
              'Model FCF EUR10,000m and shares 383m remain undated unverified estimates. '
              'Reported issuer FCF subtracts PPE and intangible purchases: 9M26 EUR10,059.5m, '
              'TTM EUR20,999.4m; not normalized sustainable FCF. '
              'Q3 OCF includes EUR7,009m changes in assets/liabilities; reconcile timing and capacity capex. '
              'Mistral revaluation is already reversed in OCF; no second cash-flow deduction. '
              'Subjective categories retained pending review; legacy valuation remains UNVERIFIED.'),
'RIVN': dict(yf='RIVN', fcf=None, shares=1415.0, r=.080, cur='USD', deliver=27.0,
    deliver_basis='REVENUE_PROXY', dl='revenue growth', sub=(7,2,0.5,5.5,6.5,0.5), pr=None, dil=2.0, clock='CONC',
    ins='NOT CHECKED', held=False, sector='Automotive', built='exact', sanity=(3,60),
    na='free cash flow -$1,924m in H1 2026; automotive gross profit still negative'),
'ROAD': dict(name='Construction Partners', yf='ROAD', fcf=150, shares=56.1, r=.090, cur='USD', deliver=14.3,
    deliver_basis='OPERATING_PROXY', dl='backlog growth', sub=(8,6,4,4.5,4,1.5), pr=4.5, dil=5.5, clock='CONC',
    ins='NOT CHECKED', held=False, sector='Industrials', built='est',
    sanity=(25,250)),
'CRM' : dict(yf='CRM',    normalization_status='REVIEW_REQUIRED', fcf=12700,  shares=950.0,  r=.080, cur='USD', deliver=14.0, deliver_basis='OPERATING_PROXY', dl='cRPO cc',          sub=(7,8,8,7.5,7.5,7),       pr=8.0, dil=9.0, clock='CONC', ins='AWARDS',      held=False, sector='Software',      built='exact', sanity=(120,450)),
'NVDA': dict(yf='NVDA',   fcf=126886, shares=24147, r=.100, cur='USD', deliver=106.0,deliver_basis='REVENUE_PROXY', dl='revenue',          sub=(10,10,8,9,6,6),         pr=2.5, dil=8.0, clock='CONC', ins='SELLING',     held=False, sector='Semis',         built='exact', sanity=(80,400), risk_floor=3.4,
    fcf_ttm=126886,
    financial_period='2025-07-28/2026-07-26',
    financial_published_at='2026-08-26',
    financial_unit='USD million',
    cash_flow_basis='ISSUER_FCF_OCF_MINUS_CAPEX_AND_PRINCIPAL',
    fcf_reconciliation={'fy2026': {'ocf': 102718, 'capex': 6042, 'principal': 101, 'fcf': 96575},
     'ytd2026_6m': {'ocf': 42779, 'capex': 3122, 'principal': 73, 'fcf': 39584},
     'ytd2027_6m': {'ocf': 74421, 'capex': 4434, 'principal': 92, 'fcf': 69895}},
    shares_source_precision='MILLION_ROUNDED',
    shares_asof='2026-07-26',
    shares_basis='ISSUED_AND_OUTSTANDING',
    shares_source_url='https://www.sec.gov/Archives/edgar/data/1045810/000104581026000075/nvda-20260726.htm',
    normalization_status='REVIEW_REQUIRED',
    financial_sources=[{'url': 'https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/nvda-20260125.htm',
      'title': 'FY2026 Form 10-K',
      'published_at': '2026-02-25',
      'period': 'FY ended2026-01-25'},
     {'url': 'https://www.sec.gov/Archives/edgar/data/1045810/000104581026000075/nvda-20260726.htm',
      'title': 'Q2 FY2027 Form 10-Q',
      'published_at': '2026-08-26',
      'period': 'H1 ended2026-07-26 and2025-07-27'},
     {'url': 'https://investor.nvidia.com/news/press-release-details/2026/NVIDIA-Announces-Financial-Results-for-Second-Quarter-Fiscal-2027/',
      'title': 'Q2 FY2027 earnings release and FCF definition',
      'published_at': '2026-08-26',
      'period': 'Q2 andH1 FY2027'}],
    boot_note=('2026-10-14 source review: issuer-defined TTM FCF USD126,886m = FY2026 96,575 minus prior6M39,584 '
     'plus current6M69,895. Definition deducts capex and related principal payments. Shares24,147m are '
     'outstanding at2026-07-26, not Q2 diluted weighted-average24,285m. No normalized FCFE/FCFF or '
     'matching-rate certification is claimed.'),
),
'SPGI': dict(yf='SPGI',   fcf=5200,   shares=293.3,  r=.075, cur='USD', deliver=7.0,  deliver_basis='OPERATING_PROXY', dl='organic cc',       sub=(8,9.5,9,6.5,4.5,9),     pr=6.0, dil=9.0, clock='CONC', ins='BUYING&middot;LILA', held=False, sector='Info Svcs',     built='exact', sanity=(200,700)),
'SAN' : dict(yf='SAN.PA', fcf=6900,   shares=1215.0, r=.080, cur='EUR', deliver=10.0, deliver_basis='REVENUE_PROXY', dl='sales cc',         sub=(8,7,7,7,8,8),           pr=9.0, dil=8.0, clock='CLOCK',ins='AWARDS',      held=False,  sector='Pharma',        built='exact', sanity=(50,140),
    normalization_status='REVIEW_REQUIRED',
    reported_cash_flow={'basis': 'ISSUER_NON_IFRS_ADJUSTED_FCF',
     'unit': 'EUR million',
     'period': 'H1 to 2026-06-30',
     'fcf': 3724,
     'ocf_per_statements': 4643,
     'ppe_and_software_acquisitions': 967,
     'broader_ppe_and_intangible_acquisitions_in_cash_flow_statement': 1296,
     'source_bridge_warning': 'Printed FCF table transposes current/prior OCF; total ties using '
                              'statement OCF 4,643, not printed bridge 3,555.'},
    reported_share_observation={'period': 'H1 to 2026-06-30',
     'basic_weighted_average_m': 1200.4,
     'diluted_weighted_average_m': 1205.5},
    reported_net_debt_observation={'date': '2026-06-30',
     'unit': 'EUR million',
     'net_debt_excluding_leases': 15513,
     'lease_liabilities_excluded': 1904},
    boot_note=('2026-10-14 source review: EUR6,900m remains an undated sustainable assumption. H1 issuer '
     'adjusted FCF EUR3,724m differs from OCF-minus-total-capex; normalization, shares and debt '
     'definitions need reconciliation. Dated primary observations and the source-table inconsistency '
     'are in the source review.'),
),
'APP' : dict(yf='APP',    fcf=4000,   shares=335.29, r=.100, cur='USD', deliver=53.0, deliver_basis='REVENUE_PROXY', dl='revenue',          sub=(9,9.5,8,8.5,3.5,7.5),   pr=5.0, dil=8.0, clock='CONC', ins='SELLING',     held=False, sector='Ad Tech',       built='exact', sanity=(100,700)),
'ABT' : dict(name='Abbott Laboratories', yf='ABT',    fcf=7824,   shares=1746.0, r=.075, cur='USD', deliver=7.0,  deliver_basis='REVENUE_PROXY', dl='comparable sales', sub=(7,7.5,7,7.5,7.5,8.5),   pr=7.5, dil=7.0, clock='DIV',  ins='MIXED',       held=False,  sector='MedTech',       built='exact', sanity=(50,200)),
'WKL' : dict(yf='WKL.AS', fcf=1250,   shares=222.439643, r=.080, cur='EUR', deliver=5.0,  deliver_basis='REVENUE_PROXY', dl='organic revenue',  sub=(6,9,8,6,5,7),           pr=8.5, dil=7.5, clock='DIV',  ins='MIXED',       held=True,  sector='Info Svcs',     built='exact', sanity=(30,150), weight=30.0,
    normalization_status='REVIEW_REQUIRED',
    reported_cash_flow={'basis': 'ISSUER_ADJUSTED_FCF_AFTER_LEASE_PRINCIPAL',
     'period': 'H1 to 2026-06-30',
     'unit': 'EUR million',
     'ocf': 694,
     'net_capex': 143,
     'lease_principal': 28,
     'addbacks_acquisition_and_divestment_costs': 10,
     'adjusted_fcf': 533,
     'fy2025_adjusted_fcf': 1348,
     'fy2026_guidance_constant_currency': [1300, 1350]},
    share_count_reconciliation={'date': '2026-09-18',
     'unit': 'shares',
     'old_issued': 232516153,
     'treasury_shares_cancelled': 7800000,
     'issued_after_cancellation': 224716153,
     'treasury_after_cancellation': 2276510,
     'outstanding_ex_treasury_derived': 222439643,
     'current_diluted_as_of_review': None,
     'limitation': 'Later Sep17–23 release reports2534 total weekly repurchases, overlapping '
                   'cancellation date. Cannot add all2534 to Sep18 treasury without trade-by-trade '
                   'timing. Later weekly listing returned dynamic placeholders; October count not '
                   'verified.'},
    reported_net_debt_observation={'date': '2026-06-30',
     'unit': 'EUR million',
     'gross_debt': 5548,
     'net_debt': 4024,
     'includes_leases': True},
    shares_asof='2026-09-18',
    shares_basis='OUTSTANDING_EX_TREASURY_DERIVED',
    shares_source_url='https://www.wolterskluwer.com/en/news/wolters-kluwer-completes-capital-reduction-2026',
    boot_note=('2026-10-14 source review: EUR1,250m remains an undated sustainable adjusted-FCF assumption. H1 '
     'issuer adjusted FCF EUR533m deducts lease principal and adds acquisition/divestment costs. '
     'Dated2026-09-18 denominator222.439643m =224.716153m issued less2.276510m treasury; later '
     'buybacks/issuance and dilution are not reconciled. This is a dated outstanding count, not an '
     'exactOct14 diluted count.'),
),
'LVMH': dict(yf='MC.PA',  fcf=13100,  shares=500.0,  r=.080, cur='EUR', deliver=2.0,  deliver_basis='REVENUE_PROXY', dl='organic revenue',  sub=(5,8,8,7.5,7.5,6.5),                    pr=None, dil=6.5, clock='CONC', ins='BUYING&middot;LILA', held=False,  sector='Luxury',        built='exact', sanity=(300,900), boot_note='2026-10-14 source review: H1 2026 operating free cash flow was EUR4,100m (H1 2025 EUR4,032m), not EUR13.1bn. FY2025 EUR11,333m implies reported TTM to June30,2026 EUR11,401m. Model EUR13,100m remains an unverified sustainable estimate. H1 organic revenue+2%, Q2+3%, recurring operating profit EUR8,691m and22.5% margin. Latest9M organic revenue+2%, Q3+1%, releasedOct12. Insider evidence must be dated and checked separately.',
    normalization_status='REVIEW_REQUIRED',
    reported_cash_flow={'basis': 'OCF_MINUS_NET_OPERATING_INVESTMENT_AND_LEASE_PRINCIPAL',
     'unit': 'EUR million',
     'fy2025_ocf': 18874,
     'fy2025_net_operating_investment': 4567,
     'fy2025_lease_principal': 2974,
     'fy2025_operating_fcf': 11333,
     'h1_2025_operating_fcf': 4032,
     'h1_2026_operating_fcf': 4100,
     'ttm_to_2026_06_30': 11401},
    share_count_observation={'date': '2026-09-30',
     'issued_shares': 494606080,
     'treasury_shares': None,
     'current_diluted_shares': None},
    reported_net_debt_observation={'date': '2026-06-30', 'unit': 'EUR million', 'net_financial_debt_excluding_leases': 8245},
    deliver_period='9M2026 organic revenue vs9M2025',
),
'UBER': dict(name='Uber Technologies', yf='UBER',   fcf=10000,  shares=2100.0, r=.080, cur='USD', deliver=24.0, deliver_basis='OPERATING_PROXY', dl='gross bookings',   sub=(6,7,8,6,8,6),           pr=7.5, dil=9.0, clock='DIV',  ins='AWARDS',      held=False,  sector='Platform',      built='exact', sanity=(40,150)),
'AVGO': dict(yf='AVGO',   fcf=35000,  shares=4757.0, r=.100, cur='USD', deliver=48.0, deliver_basis='REVENUE_PROXY', dl='revenue',          sub=(9.5,9.5,9.5,7.5,2.5,7), pr=2.0, dil=6.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Semis',         built='exact', sanity=(100,1000)),
'ONON': dict(name='On Holding', yf='ONON',   fcf=437,    shares=416.0,  r=.090, cur='USD', deliver=21.6, deliver_basis='REVENUE_PROXY', dl='revenue cc',       sub=(8.5,8.5,7,9,3.5,1.5),   pr=6.0, dil=6.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Apparel',       built='est',   sanity=(10,120)),
'VICI': dict(yf='VICI',   fcf=2480,   shares=1000.0, r=.075, cur='USD', deliver=3.3,  deliver_basis='OPERATING_PROXY', dl='AFFO/share',       sub=None,                    pr=8.0, dil=3.5, clock='CONC', ins='AWARDS',      held=False,  sector='REIT',          built='back-solved', sanity=(15,60), score_fixed=6.8),
'ENB' : dict(yf='ENB.TO', fcf=12900,  shares=2184.0, r=.075, cur='CAD', deliver=5.0,  deliver_basis='CASH_FLOW', dl='DCF/share CAGR',   sub=(5,6,5,3.5,6,8.5),       pr=8.5, dil=6.0, clock='CONC', ins='NOT CHECKED', held=False,  sector='Midstream',     built='exact', sanity=(30,120),
    normalization_status='REVIEW_REQUIRED',
    cash_flow_basis='ISSUER_DISTRIBUTABLE_CASH_FLOW_TO_COMMON_EQUITY',
    reported_cash_flow={'currency': 'CAD',
     'unit': 'million',
     'period': 'H1 to 2026-06-30',
     'ocf': 6453,
     'capital_expenditures': 5414,
     'intangible_additions': 135,
     'ocf_minus_capex_and_intangibles_derived': 904,
     'distributable_cash_flow': 6799,
     'maintenance_capital': 445},
    guidance_reconciliation={'period': 'FY2026',
     'dcf_per_share_low_CAD': 5.7,
     'dcf_per_share_high_CAD': 6.1,
     'dcf_per_share_midpoint_CAD': 5.9,
     'model_fcf_per_share_CAD': 5.906593406593407,
     'midpoint_times_Q2_basic_shares_CAD_m': 12885.6,
     'evidence_label': 'derived_calculation_not_reported_total_cashflow'},
    share_count_reconciliation={'unit': 'million shares',
     'date': '2026-06-30',
     'reported_point_in_time_rounded': 2184,
     'q2_basic_weighted_average': 2184,
     'q2_diluted_weighted_average': 2190,
     'september14_new_common_shares': 44.735,
     'rounded_June_base_plus_new_issue_derived': 2228.735,
     'current_diluted_shares': None,
     'limitation': '2,228.735m is a mechanical bridge from roundedJune shares, not an exactOct14 '
                   'count. Add subsequent options/RSU issuance and dilution.'},
    reported_net_debt_components={'date': '2026-06-30',
     'unit': 'CAD million',
     'short_term_borrowings': 1569,
     'current_long_term_debt': 6711,
     'long_term_debt': 103852,
     'cash_and_equivalents': 2012,
     'simple_debt_less_cash_derived': 110120,
     'preferred_share_capital': 6818,
     'noncontrolling_interests': 2760,
     'redeemable_noncontrolling_interest': 736,
     'limitation': 'Simple110,120m debt-less-cash is not a completed EV/equity bridge; '
                   'financelease/operatinglease, hybrid, pension, restrictedcash and otherclaims '
                   'policy must align. Sep equity proceeds and acquisitions need proforma bridge.'},
    boot_note=('2026-10-14 source review: CAD12,900m is a DCF-based underwriting assumption, not reported '
     'OCF-minus-total-capex. Guidance midpoint CAD5.90/share times the old2,184m base gives '
     'CAD12,885.6m. Sep14 issuance added44.735m common shares; current post-offering share, '
     'acquisition and net-debt bridge remains open. This levered common-equity DCF must not be labeled '
     'FCFF.'),
),
'PFE' : dict(yf='PFE',    fcf=10985,   shares=5699.673589, r=.080, cur='USD', deliver=-1.8, deliver_basis='UNSPECIFIED', dl='FY guide vs FY25', sub=(4,6.5,5.5,4,8.5,7),     pr=6.5, dil=5.5, clock='CLOCK',ins='BUYING',      held=False,  sector='Pharma',        built='exact', sanity=(10,60),
    fcf_ttm=10985,
    financial_period='2025-06-30/2026-06-28',
    financial_published_at='2026-08-04',
    financial_unit='USD million',
    cash_flow_basis='OCF_MINUS_CAPEX',
    fcf_reconciliation={'fy2025': {'ocf': 11704, 'capex': 2629},
     'ytd2025_6m': {'ocf': 1753, 'capex': 1182},
     'ytd2026_6m': {'ocf': 3450, 'capex': 969}},
    shares_asof='2026-07-29',
    shares_basis='ISSUED_AND_OUTSTANDING',
    shares_source_url='https://www.sec.gov/Archives/edgar/data/78003/000007800326000095/pfe-20260628.htm',
    normalization_status='REVIEW_REQUIRED',
    financial_sources=[{'url': 'https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm',
      'title': 'FY2025 Form 10-K',
      'published_at': '2026-02-26',
      'period': 'FY2025'},
     {'url': 'https://www.sec.gov/Archives/edgar/data/78003/000007800326000095/pfe-20260628.htm',
      'title': 'Q2 2026 Form 10-Q',
      'published_at': '2026-08-04',
      'period': 'H1 ended2026-06-28 and2025-06-29; shares2026-07-29'}],
    boot_note=('2026-10-14 source review: reported TTM OCF-minus-PPE USD10,985m = FY2025 9,075 minus H1 2025 571 '
     'plus H1 2026 2,481. This replaces the undated USD9,480m draft with a reported proxy, not '
     'normalized cash flow. Shares5,699.673589m outstanding2026-07-29. Sustainable normalization and '
     'the cash-flow/rate contract need review.'),
),
# [FIX 5] NGV inputs restored -- these were computed and then dropped back to None
'ROL' : dict(name='Rollins', yf='ROL',    fcf=502,    shares=475.3,  r=.075, cur='USD', deliver=5.7,  deliver_basis='REVENUE_PROXY', dl='organic revenue',  sub=None,                    pr=4.5, dil=6.0, clock='CONC', ins='SELLING',     held=False, sector='Services',      built='exact', sanity=(15,80), score_fixed=6.47),
'LULU': dict(yf='LULU',   fcf=850,   shares=110.710025,  r=.090, cur='USD', deliver=-6.0, deliver_basis='REVENUE_PROXY', dl='FY revenue guide',         sub=(1.5,7,6,9,8.5,5),         pr=None, dil=7.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Apparel',       built='exact',   sanity=(80,500), boot_note='2026-10-14 source review: USD850m remains a selected sustainable assumption without a completed normalization bridge. Reported TTM OCF-minus-PPE is USD1,354.336m; H1 includes USD134.5m tariff refund plus USD4.1m interest. Do not subtract pre-tax receipts mechanically without cash-tax reconciliation. Shares110.710025m at2026-08-28 include common plus exchangeable shares; special voting shares are not counted again.',
    shares_asof='2026-08-28',
    shares_basis='COMMON_PLUS_EXCHANGEABLE_OUTSTANDING',
    shares_source_url='https://www.sec.gov/Archives/edgar/data/1397187/000139718726000127/lulu-20260802.htm',
    reported_fcf_ttm=1354.336,
    reported_fcf_period='2025-08-04/2026-08-02',
    reported_fcf_published_at='2026-09-03',
    reported_fcf_basis='OCF_MINUS_CAPEX',
    reported_fcf_reconciliation={'fy2025': {'ocf': 1602.477, 'capex': 680.802},
     'ytd2025_6m': {'ocf': 209.722, 'capex': 330.161},
     'ytd2026_6m': {'ocf': 589.278, 'capex': 277.056}},
    cash_flow_basis='SELECTED_NORMALIZED_ASSUMPTION',
    normalization_status='REVIEW_REQUIRED',
    financial_sources=[{'url': 'https://www.sec.gov/Archives/edgar/data/1397187/000139718726000020/lulu-20260201.htm',
      'title': 'FY2025 Form 10-K',
      'published_at': '2026-03-17',
      'period': 'FY ended2026-02-01'},
     {'url': 'https://www.sec.gov/Archives/edgar/data/1397187/000139718726000127/lulu-20260802.htm',
      'title': 'Q2 FY2026 Form 10-Q',
      'published_at': '2026-09-03',
      'period': 'H1 ended2026-08-02 and2025-08-03; shares2026-08-28'}],
),
'PL'  : dict(yf='PL',     fcf=52.9,   shares=356.0,  r=.100, cur='USD', deliver=58.0, deliver_basis='REVENUE_PROXY', dl='revenue growth',          sub=(9.5,4,5,8.5,1.5,1),       pr=None, dil=2.5, clock='CONC', ins='SELLING',     held=False, sector='Space',         built='exact', sanity=(2,80), boot_note='Q2 FY2027 reported 3 Sep 2026: revenue $116.1m beat the $102-107m guide, +58% YoY accelerating from +42%, backlog ~$1bn +72%, first adjusted-profitable quarter, FY27 guide raised to $430-441m, cash $730.8m. FCF is the problem: +$52.9m FY26 then -$2.5m in Q1 FY27, so the NGV rests on a lumpy prepayment-driven number.'),
# --- NGV N/A by judgement. reason recorded; these will never take a price. -------
'MSFT': dict(name='Microsoft', yf='MSFT', fcf=66987.0, shares=7425.55, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.0,5.0,5.0,8.0,5.0,9.0), pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', sanity=(174.6,1107.44)),
'AAPL': dict(name='Apple', yf='AAPL', fcf=136683.0, shares=14594.18, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.0,5.0,5.0,8.0,5.0,9.0), pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', sanity=(112.97,689.14)),
'KO': dict(name='Coca-Cola', yf='KO', fcf=14297.0, shares=4302.55, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.0,5.0,5.0,7.0,5.0,6.0), pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', sanity=(32.67,184.98)),
'CVX': dict(name='Chevron', yf='CVX', fcf=27012.0, shares=1961.6, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.0,5.0,5.0,8.0,5.0,7.5), pr=None, dil=0.5, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='auto', sanity=(73.25,429.42), midcycle=True,
    boot_note='2026-11-08: valued on the multi-year reported cash-flow mean, not the TTM at war-premium oil '
              '(AGENTS.md). Hess (closed July 2025) sits only in the newest year while the share count already '
              'includes it, so the per-share mean is conservative until the cycle is reviewed.'),
'AMAT': dict(name='Applied Materials', yf='AMAT', fcf=5343.0, shares=793.6, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.0,5.0,5.0,8.0,5.0,9.0), pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', sanity=(77.24,1479.34)),
'PHR': dict(name='Phreesia', yf='PHR', fcf=63.3, shares=61.77, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.0,5.0,5.0,8.0,5.0,1.0), pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', sanity=(3.88,63.66)),
# RCAT 2026-11-27 Yahoo 52-week range: USD 1.56–18.78; apply the standard 0.5x/2x bounds.
'RCAT': dict(yf='RCAT', fcf=None, shares=152.71, r=0.08, cur='USD', deliver=None, dl='', sub=(5.0,5.0,5.0,6.0,5.0,1.0), pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', sanity=(0.78,37.56), na='free cash flow -157.7m -- a NEGATIVE fcf was written straight into the row, which makes NGV negative'),
'ADSK': dict(name='Autodesk', yf='ADSK', fcf=2694.0, shares=211.15, r=0.08, cur='USD', deliver=22.4, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(8.5,7.5,9.5,8.0,5.0,6.0), pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', sanity=(92.75,658.18)),
'GAW': dict(name='Games Workshop', yf='GAW.L', cur='GBp',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    sector='Consumer Cyclical', built='watch', normalization_status='REVIEW_REQUIRED',
    sanity=(7000, 40000), fundamentals_refresh='PRIMARY_REVIEW_ONLY', primary_inputs_only=True,
    cash_flow_basis='ISSUER_CONSOLIDATED_CASH_FLOW',
    na='Yahoo returns no usable cash flow or share count for GAW.L. Use the dated FY cash-flow statement (52 weeks to 31 May) and EPS share counts from the results RNS.',
    financial_sources=[{
        'url':'https://www.investegate.co.uk/announcement/rns/games-workshop-group--gaw/results-for-the-52-week-period-ended-31-may-2026/9689924',
        'title':'Games Workshop results for the 52 weeks ended 31 May 2026 (RNS)', 'period':'2026-05-31'
    }],
    boot_note='2026-12-09 review: FY2026 revenue GBP 659.7m (+6.8%; core +10.9%, licensing 32.9m vs 52.5m), operating profit 275.0m, PBT 275.7m, '
        'FCF proxy 205.1m after lease principal, no borrowings, cash 182.9m, dividends paid 160.1m. Dec 8 trading update: H1 FY27 core revenue at least 345m (+9%), PBT at least 150m.'),
'GILD': dict(name='Gilead Sciences', yf='GILD', fcf=12943.0, shares=1239.96, r=0.08, cur='USD', deliver=5.9, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.5,9.0,9.5,5.0,5.0,6.0), pr=None, dil=7.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', sanity=(54.23,314.58), boot_note='balance sheet auto-scored 1.5 (net debt/EBITDA >5x); Gilead runs nearer 1.5-2x -- reset to 5.0 until EBITDA is verified'),
'AG'  : dict(name='First Majestic Silver', yf='AG', fcf=180, fcf_ttm=614, shares=492.91, r=.11, cur='USD', deliver=None, dl='n/a - see note', sub=(9,8,7,9,5,7), pr=None, dil=6.0, clock='DIV', ins='SELLING', held=False, sector='Materials', built='mid-cycle', midcycle=True, sanity=(3,300), boot_note='silver; the most cyclical row in the table | deliver blanked: production growth ignores the price half of a producer cash flow, so the cushion read negative by construction'),
'BABA': dict(yf='BABA', fcf=None, shares=2485.62, r=0.08, cur='USD', deliver=2.7, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(4.0,4.0,1.5,7.0,5.0,9.0), pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', sanity=(45.99,385.34), na='Yahoo returned FCF of -50,724m, not credible for Alibaba. Treated as a bad pull, NOT as evidence of cash burn.'),
'BYRN': dict(yf='BYRN', fcf=None, shares=22.8, r=0.08, cur='USD', deliver=26.9, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(8.5,2.0,1.5,6.0,5.0,1.0), pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', sanity=(1.59,61.24), na='free cash flow non-positive (-0.5m)'),
'FSLR': dict(name='First Solar', yf='FSLR', fcf=None, shares=107.0, r=.090, cur='USD', deliver=-4.0,
    deliver_basis='REVENUE_PROXY', dl='net sales YoY', sub=(4,8.5,1,7.5,7.5,1), pr=None, dil=6.5, clock='CLOCK',
    ins='NOT CHECKED', held=False, sector='Semis', built='exact', sanity=(60,600),
    cash_scenario=dict(name='unsold Section 45X credits counted as cash at the 2025 sale price', basis='TTM',
        period='2026-09-30', add=854.2,
        note=('Government grants receivable rose from $980.4m (30 Sep 2025) to $1,874.9m (30 Sep 2026), a $894.5m '
              'net build of credits generated but not yet sold or refunded; counted at 95.5%, the price of the '
              'October 2025 sale ($668.2m for $699.7m of credits).'),
        sources=['https://www.sec.gov/Archives/edgar/data/1274494/000127449426000212/fslr-20260930.htm',
                 'https://www.sec.gov/Archives/edgar/data/1274494/000127449425000082/fslr-20250930.htm']),
    na='9M 2026 (10-Q): operating cash -$402.7m after a $1,285.8m build of unsold Section 45X credits (government grants receivable $1,874.9m at 30 Sep 2026; no 2026 credit sales), capex -$434.7m. Excluding that build the 9M cash after capex was about $448m. The margin is policy: Section 45X credits decline after 2029.'),
'SITE': dict(name='SiteOne Landscape Supply', yf='SITE', fcf=250.2, shares=43.66, r=.080, cur='USD', deliver=5.2, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.5,4.0,6.0,6.0,5.0,6.0), pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', sanity=(45.03,337.12)),
'TSLA': dict(name='Tesla', yf='TSLA', fcf=5755.0, shares=3949.55, r=0.08, cur='USD', deliver=6.1, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(5.5,4.0,6.0,8.0,5.0,1.0), pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', sanity=(148.69,997.66)),
'PG'  : dict(yf='PG', fcf=15147.0, shares=2324.43, r=0.08, cur='USD', deliver=3.3, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(4.0,7.5,7.5,7.0,5.0,7.5), pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', sanity=(68.81,334.5)),
'CSGP': dict(name='CoStar Group', yf='CSGP', fcf=227.0, shares=405.2, r=0.08, cur='USD', deliver=30.0, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(8.5,4.0,6.0,9.5,5.0,9.0), pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Real Estate', built='auto', sanity=(12.94,183.78)),
'OXY' : dict(yf='OXY', fcf=3900, fcf_ttm=4793, shares=999.64, r=.105, cur='USD', deliver=None, dl='n/a - see note', sub=(2,7.5,7,6,6,6), pr=None, dil=6.0, clock='DIV', ins='BUYING', held=False, sector='Energy', built='mid-cycle', midcycle=True, sanity=(3,300),
    boot_note=('2026-11-02 review: OxyChem sold to Berkshire, closed 2 Jan 2026 (adjusted USD9,472m); '
        'principal debt USD11,818m at 30 Jun 2026 (YE2025 20,427m). The FY2022-25 mid-cycle FCF mean contains '
        '2022 peak oil and pre-sale OxyChem periods, and fcf/shares ignores the USD8.5bn 8% preferred '
        '(USD680m/yr, 105% call Aug 2029) and 101.8m warrants. Insider BUYING: CEO open-market buy 4,770 at '
        'USD52.38 on 23 Jun 2026, director 5,000 at USD38.98 on 16 Dec 2025, no open-market sales found. '
        'See docs/analysis/OXY-2026-11-02.md | deliver blanked: production growth ignores the price half of a '
        'producer cash flow, so the cushion read negative by construction')),
'SPCX': dict(yf='SPCX', fcf=None, shares=13181.78, r=0.08, cur='USD', deliver=47.3, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(9.5,2.0,1.5,9.5,5.0,1.0), pr=None, dil=5.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', sanity=(52.42,451.28), na='Yahoo returned FCF of -32,522m on 13.2bn shares. Not credible -- a bad pull, not evidence of cash burn. Verify what this symbol actually is before trusting any of it.'),
'JEQE': dict(yf='JEQE.DE', fcf=None, shares=None, r=.080, cur='EUR', deliver=None,
    dl='', sub=None, pr=None, dil=6.0, clock='CONC', ins='N/A - FUND', held=False,
    sector='Technology', built='fund', sanity=(8,60),
    na='fund, not a company. No single free cash flow to capitalise, so no NGV. '
       'A covered-call overlay on the Nasdaq-100: 109 holdings, top 10 = 49.4%. '
       'The framework cannot score it and should not pretend to.'),
'REP' : dict(yf='REP.MC', fcf=1800, fcf_ttm=2604, shares=1150.0, r=.105, cur='EUR',
    deliver=None, dl='n/a - see note', sub=(5.5,6.5,7,6.5,7,9), pr=None, dil=8.5,
    clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='mid-cycle',
    midcycle=True, sanity=(4,60),
    boot_note='mid-cycle FCF EUR1.8bn against H1-2026 annualised EUR2.6bn. Brent averaged $104 in Q2, up 53% YoY, and adjusted net income rose 135% on production up 4% q/q -- a price event, not a business event. Spanish withholding 19% on a 4.8% yield = 0.91%/yr unrecoverable, on top of ENG.'),
'AWK' : dict(yf='AWK', fcf=None, shares=194.0, r=.070, cur='USD', deliver=7.6,
    deliver_basis='EARNINGS_PROXY', dl='adj. EPS guide vs FY25', sub=(6.5,6,2,4.5,5.5,6.5), pr=None, dil=3.5,
    clock='DIV', ins='NOT CHECKED', held=False, sector='Utilities', built='exact',
    sanity=(40,320),
    na='regulated water utility. 2025 operating cash flow $2.06bn against $3.13bn capex, so free cash flow is negative and stays negative BY PLAN: $19-20bn of investment 2026-2030. NGV cannot be built from a cash line the business is designed not to produce. Value here is rate base times allowed return, which this framework does not compute. Same structural problem as ENG.'),
'MRVL': dict(name='Marvell Technology', yf='MRVL', fcf=2100, shares=921.0, r=.100, cur='USD', deliver=37.0,
    deliver_basis='REVENUE_PROXY', dl='revenue growth', sub=(9.5,5.5,7.5,6.5,1.5,2), pr=None, dil=3.0, clock='CONC',
    ins='NOT CHECKED', held=False, sector='Semis', built='est', sanity=(40,500),
    boot_note='Q2 FY2027 reported 27 Aug 2026. Revenue $2.739bn +37%, Data Center +46% and 79% of the mix, guidance raised twice for FY27 AND FY28. GAAP net income $308m vs non-GAAP $866m -- a $558m gap, mostly stock comp and amortisation. Google warrant for up to 7% of shares is the dilution risk. $120bn Google deal produces material revenue only from FY2029.'),
'AR'  : dict(yf='AR', fcf=728.3865, fcf_ttm=1133.678, shares=307.136, r=.105, cur='USD', deliver=None, dl='n/a - see note', sub=(8,8,6.5,6,6,4), pr=None, dil=6.0, clock='DIV', ins='SELLING', held=False, sector='Energy', built='mid-cycle', midcycle=True, sanity=(3,300), boot_note='Q3 2026 primary cash bridge: full capex included. FY2022-25 mean FCF is a historical proxy, not normalized FCFE; HG/Utica perimeter and minority distributions remain under review. Insider activity not checked in this earnings update.'),
'DVN' : dict(yf='DVN', fcf=None, fcf_ttm=None, shares=1149.9, r=.105, cur='USD',
    deliver=None, deliver_basis='PRODUCTION', dl='no comparable cash-flow forecast',
    sub=(6,7,6.5,5,7,7), pr=None, dil=5.0, clock='DIV', ins='PARTIAL',
    held=False, sector='Energy', built='primary-review', midcycle=True, sanity=(3,300),
    fundamentals_refresh='PRIMARY_REVIEW_ONLY', normalization_status='REVIEW_REQUIRED',
    financial_unit='USD million', financial_period='2026-04-01/2026-06-30',
    financial_published_at='2026-08-05', cash_flow_basis='UNRESOLVED_MID_CYCLE',
    shares_basis='ROUNDED_ISSUED_MINUS_TREASURY', shares_asof='2026-06-30',
    shares_source_url='https://www.sec.gov/Archives/edgar/data/1090012/000119312526334340/dvn-20260630.htm',
    reported_cash_flow={'q2_2026': {'ocf':3674, 'balance_sheet_changes':924,
        'after_tax_restructuring':174, 'cash_capex':1318,
        'accrued_operating_capex':1269, 'property_acquisitions':2729,
        'ocf_minus_cash_capex':2356, 'issuer_adjusted_fcf':1655,
        'cash_dividends':366, 'cash_buybacks':197}},
    reported_capital={'as_of':'2026-06-30', 'debt':11388, 'unrestricted_cash':950,
        'restricted_cash':59, 'finance_leases':40, 'aro_current':54, 'aro_noncurrent':1169,
        'issued_shares_m':1150, 'treasury_shares_m':0.1,
        'q2_diluted_weighted_shares_m':940},
    financial_sources=[{'url':'https://www.sec.gov/Archives/edgar/data/1090012/000119312526334340/dvn-20260630.htm',
        'title':'Devon Q2 2026 Form 10-Q', 'published_at':'2026-08-05', 'period':'Q2/H1 2026'},
        {'url':'https://www.sec.gov/Archives/edgar/data/1090012/000119312526332824/d359332dex992.htm',
        'title':'Devon Q2 2026 financial tables and non-GAAP reconciliation',
        'published_at':'2026-08-05', 'period':'Q2 2026'}],
    boot_note='2026-10-23 primary review: Coterra consolidated only from May7. '
        'June30 rounded shares 1,150m issued less 0.1m treasury = 1,149.9m; not Q2 EPS-weighted 940m. '
        'Legacy 2,600m FCF and 2,150m TTM have no combined-company bridge and are withdrawn. '
        'Q2 OCF 3,674m less cash capex 1,318m = 2,356m; issuer adjusted FCF 1,655m uses '
        'accrued capex and excludes acquisitions. Neither is annual normalized FCFE. '
        'Conditional DCF base USD36.91 includes Eagle Ford; sustainable reinvestment, sale taxes, '
        'lost cash flow and current diluted shares remain unresolved. See source review. '
        'Stored category estimates are unchanged and unapproved; no production-growth cushion.'),
'CNX' : dict(name='CNX Resources', yf='CNX', fcf=440, fcf_ttm=525, shares=145.0, r=.1, cur='USD', deliver=None, dl='n/a - see note', sub=(3.5,6.5,7,6,7.5,8), pr=None, dil=6.0, clock='DIV', ins='SELLING', held=False, sector='Energy', built='mid-cycle', midcycle=True, sanity=(3,300), boot_note='26 consecutive positive-FCF quarters; gas | deliver blanked: production growth ignores the price half of a producer cash flow, so the cushion read negative by construction'),
'MRNA': dict(yf='MRNA',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=None, dil=5.0, clock='CONC', ins='SELLING', held=False, sector='Biotech',  built='exact', na='FCF deeply negative', score_fixed=2.97),
'BNTX': dict(yf='BNTX',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=None, dil=7.5, clock='CONC', ins='SELLING', held=False, sector='Biotech',  built='exact', na='FCF negative', score_fixed=4.29),
'INTC': dict(name='Intel', yf='INTC',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=None, dil=1.0, clock='CONC', ins='BUYING',  held=False, sector='Semis',    built='exact', na='adj. FCF -$8.4bn in the quarter', score_fixed=4.15),
'CRWV': dict(yf='CRWV',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=None, dil=0.5, clock='CLOCK',ins='SELLING', held=False, sector='AI Infra', built='exact', na='no steady-state FCF', score_fixed=3.41),
'NBIS': dict(yf='NBIS',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=None, dil=1.5, clock='CONC', ins='SELLING', held=False, sector='AI Infra', built='exact', na='no steady-state FCF', score_fixed=4.29),
'OPEN': dict(yf='OPEN',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=None, dil=6.0, clock='CONC', ins='BUYING',  held=False, sector='Platform', built='exact', na='FCF tracks the inventory cycle', score_fixed=3.44),
'BA'  : dict(name='Boeing', yf='BA',     fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=(6.5,3,4.5,5,4,1.5), pr=None, dil=5.5, clock='CONC', ins='BUYING', held=False, sector='Aerospace', built='exact', na='trailing FCF negative; guide is a forecast'),
'TEM' : dict(yf='TEM',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=(8,3.5,4,6,4,0.5), pr=None, dil=2.5, clock='CONC', ins='SELLING', held=False, sector='Health Data', built='exact', na='operating cash flow negative'),
# --- awaiting FCF + shares. price will fetch; NGV stays None until filled. ------
'ISRG': dict(yf='ISRG',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=2.5, dil=8.0, clock='CLOCK',ins='SELLING', held=False, sector='MedTech',    built='back-solved', score_fixed=6.65),
'VST' : dict(name='Vistra', yf='VST',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=6.0, dil=8.5, clock='DIV',  ins='MIXED',   held=False, sector='Utilities',  built='back-solved', score_fixed=6.58),
'SE'  : dict(name='Sea Limited', yf='SE',     fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=5.5, dil=4.5, clock='CONC', ins='SELLING', held=False, sector='Platform',   built='back-solved', score_fixed=6.47),
'UNH' : dict(yf='UNH', fcf=22826, fcf_ttm=22826, shares=897.594847, r=.080, cur='USD',
    deliver=None, dl='', sub=None, pr=5.5, dil=8.5, clock='DIV', ins='SELLING',
    held=False, sector='Health Ins', built='issuer-ttm', score_fixed=6.35,
    cash_flow_basis='OCF_MINUS_CAPEX', financial_period='2025-10-01/2026-09-30',
    financial_published_at='2026-10-13', financial_unit='USD million',
    # Annual cash flow less the comparable prior YTD plus current YTD. Capex
    # includes property, equipment and capitalized software, excluding M&A.
    fcf_reconciliation=dict(fy2025=dict(ocf=19697, capex=3622),
                            ytd2025_9m=dict(ocf=18589, capex=2674),
                            ytd2026_9m=dict(ocf=25087, capex=2421)),
    financial_sources=[
        dict(url='https://www.unitedhealthgroup.com/content/dam/UHG/PDF/investors/2025/UNH-Q4-2025-Form-10-K.pdf',
             period='FY2025', page=45,
             sha256='6f49d20d3e564c5d55fad592090de53b05d8b51420acfbab88d5b9ada2ffd4fe'),
        dict(url='https://www.unitedhealthgroup.com/content/dam/UHG/PDF/investors/2026/unh-reports-third-quarter-2026-results.pdf',
             period='9M2026 and 9M2025', published_at='2026-10-13', page=11,
             sha256='e88305dac725e41a4365385ca35645295b7dbc2a1e0a244f342db861f4045155')],
    shares_basis='ISSUED_AND_OUTSTANDING', shares_asof='2026-07-31',
    shares_source_url='https://www.unitedhealthgroup.com/content/dam/UHG/PDF/investors/2026/UNH_2026.6.30_10-Q.pdf',
    shares_source_sha256='17a854ba86316ed1b6b42b99b6ec4a53319e47c7fa9378227ce4f115ef119979',
    # The Q3 release discloses EPS weighted shares, not a new point-in-time
    # common share count. Retain the latest count read from a primary cover.
    normalization_status='REVIEW_REQUIRED',
    boot_note='2026-10-13: issuer TTM OCF $26,195m minus capex $3,369m = $22,826m; '
              'not normalized distributable cash. TTM net operating asset/liability inflow $3,832m; '
              'FY2025 included early receipts expected in 2026. Q3 reserve development $610m and '
              'loss-contract reserve decrease $95m are earnings items, not automatic cash-flow haircuts. '
              'Regulated subsidiary capital/dividend restrictions and cash one-offs need reconciliation. '
              'Shares 897.594847m as of 2026-07-31; Q3 diluted weighted 902m is a different basis. '
              'Legacy WACC-capitalized proxy remains UNVERIFIED, not FCFE/FCFF; '
              'score_fixed 6.35 retained, category review pending.'),
'CMCSA':dict(name='Comcast', yf='CMCSA',  fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=9.5, dil=6.0, clock='CLOCK',ins='SELLING', held=False, sector='Media',      built='back-solved', score_fixed=6.25),
'NVO' : dict(name='Novo Nordisk', share_count_override=dict(shares=4420750520., asof='2026-08-03', basis='A_AND_B_SHARES_EX_TREASURY',
                 note='4,465,000,000 A+B shares (DKK 446.5m capital at DKK 0.10) less 44,249,480 treasury B shares; 1 ADR = 1 B share. Yahoo reports only the B class.',
                 sources=('https://www.sec.gov/Archives/edgar/data/353278/000117184326001967/f6k_032726.htm',
                          'https://www.novonordisk.com/news-and-media/news-and-ir-materials.html')),
             yf='NVO',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=6.0, dil=6.0, clock='CLOCK',ins='REGIME',  held=False, sector='Pharma',     built='back-solved', score_fixed=6.15),
'ENG' : dict(yf='ENG.MC', fcf=None, shares=261.990074, r=.075, cur='EUR',
    deliver=-5.4, deliver_basis='EARNINGS_PROXY', dl='9M recurring net profit',
    sub=None, pr=8.0, dil=6.0, clock='CLOCK', ins='BUYING', held=False,
    sector='Utilities', built='back-solved', sanity=(5,40), score_fixed=6.0,
    na='Sustainable equity cash and investment funding unresolved; FFO is not FCFE. See enagas.html for dated conditional DCF and reverse DCF.',
    financial_unit='EUR million', financial_period='2026-01-01/2026-09-30',
    financial_published_at='2026-10-20', cash_flow_basis='FFO_REPORTED_NOT_FCFE',
    normalization_status='REVIEW_REQUIRED', shares_asof='2026-10-20',
    shares_basis='ISSUED_SHARE_PROXY_NOT_TREASURY_ADJUSTED',
    shares_source_url='https://www.enagas.es/es/accionistas-inversores/informacion-bursatil/precio-accion/',
    reported_cash_flow={'ffo_9m2026':439.0, 'ocf_9m2026':274.8,
        'fcf_9m2026':-341.2, 'ffo_ttm_rounded':612.0,
        'transaction_adjusted_9m_cash':183.8, 'net_debt_9m2026':2979.0},
    financial_sources=[{'url':'https://www.enagas.es/content/dam/enagas/en/files/accionistas-e-inversores/informacion-economico-financiera/informes-resultados-presentaciones/informacion-publica-periodica/Nota%20CNMV%20Results%209M2026.pdf', 'title':'Enagas 9M2026 results report',
        'published_at':'2026-10-20', 'period':'9M2026 and 9M2025'}],
    boot_note='2026-10-20: 9M recurring profit EUR195.8m (-5.4%); FY guide EUR235m profit/EUR620m EBITDA and EUR1 dividend. Rounded rolling FFO EUR612m is not normalized FCFE. Issued-share proxy261.990074m. See enagas.html for scenario-only DCF/reverse DCF; approved rating and audited composite remain unavailable. Fixed6.0 is an unchanged legacy total, not a newly reviewed score.'),
'META': dict(name='Meta Platforms', yf='META',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=3.0, dil=8.0, clock='CONC', ins='SELLING', held=False, sector='AdTech',     built='back-solved', score_fixed=5.83),
'DIS' : dict(name='Walt Disney', yf='DIS',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=4.0, dil=9.0, clock='DIV',  ins='AWARDS',  held=True, sector='Media',      built='back-solved', score_fixed=5.62, weight=20.0),
'PEP' : dict(name='PepsiCo', yf='PEP',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=5.0, dil=7.0, clock='DIV',  ins='SELLING', held=False, sector='Staples',    built='back-solved', score_fixed=5.5),
'BSX' : dict(name='Boston Scientific', yf='BSX',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=4.0, dil=6.0, clock='DIV',  ins='BUYING&middot;LILA', held=False, sector='MedTech',built='exact', score_fixed=5.4),
'WIX' : dict(yf='WIX',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=(6,3,4,2,8,5), pr=9.5, dil=8.5, clock='CONC', ins='AWARDS', held=False, sector='Software', built='exact'),
'GRAB': dict(yf='GRAB',   fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=2.5, dil=5.5, clock='CONC', ins='SELLING', held=False, sector='Platform',   built='back-solved', score_fixed=5.23, na='TTM IFRS free cash flow negative (-186m)'),
'NOW' : dict(name='ServiceNow', yf='NOW',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=2.0, dil=6.0, clock='CONC', ins='SELLING', held=False, sector='Software',   built='exact', score_fixed=5.22),
'MCD' : dict(name="McDonald's", yf='MCD',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=2.5, dil=7.0, clock='DIV',  ins='SELLING', held=False, sector='Restaurant', built='back-solved', score_fixed=5.2),
'TTD' : dict(name='The Trade Desk', yf='TTD',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=2.5, dil=9.0, clock='CONC', ins='BUYING',  held=False, sector='Ad Tech',    built='back-solved', score_fixed=4.7),
'NKE' : dict(name='Nike', yf='NKE',    fcf=None, shares=None, r=.080, cur='USD', deliver=None, dl='', sub=None, pr=4.5, dil=7.0, clock='DIV',  ins='BUYING',  held=False, sector='Apparel',    built='exact', score_fixed=4.6),
'ZTS' : dict(yf='ZTS', fcf=None, fcf_ttm=None, shares=413.223602, r=.080, cur='USD',
    deliver=None, dl='no comparable cash-flow forecast', sub=None, pr=4.5, dil=6.0,
    clock='CLOCK', ins='NOT CHECKED', held=False, sector='Animal Health',
    built='primary-review', score_fixed=4.55, fundamentals_refresh='PRIMARY_REVIEW_ONLY',
    normalization_status='REVIEW_REQUIRED', financial_unit='USD million',
    financial_period='2026-01-01/2026-06-30', financial_published_at='2026-08-06',
    cash_flow_basis='UNRESOLVED_ANNUAL_RECAST',
    shares_basis='ISSUED_AND_OUTSTANDING', shares_asof='2026-07-31',
    shares_source_url='https://www.sec.gov/Archives/edgar/data/1555280/000155528026000040/zts-20260630.htm',
    reported_cash_flow={'h1_2026': {'ocf':1056, 'cash_capex':227,
        'ocf_minus_cash_capex':829, 'cash_dividends':447,
        'cash_buybacks_including_excise':1190, 'sbc':51},
        'h1_2025_recast': {'ocf':1120, 'cash_capex':324, 'ocf_minus_cash_capex':796},
        'h1_2025_original_ocf':1073, 'ttm_fcf':None},
    reported_capital={'as_of':'2026-06-30', 'financial_debt':9048,
        'cash_including_restricted':1476, 'restricted_cash':3,
        'short_term_investments':200, 'outstanding_shares_m':414.154046},
    reported_guidance={'as_of':'2026-08-06', 'period':'FY2026',
        'revenue_low':9120, 'revenue_high':9320, 'organic_operational_growth_low':-3,
        'organic_operational_growth_high':-1, 'adjusted_eps_low':6.15,
        'adjusted_eps_high':6.25, 'gaap_eps_low':5.55, 'gaap_eps_high':5.65},
    financial_sources=[{'url':'https://www.sec.gov/Archives/edgar/data/1555280/000155528026000040/zts-20260630.htm',
        'title':'Zoetis Q2 2026 Form 10-Q, including fiscal-year alignment recast',
        'published_at':'2026-08-06', 'period':'H1 2026 and recast H1 2025'},
        {'url':'https://investor.zoetis.com/news/news-details/2026/Zoetis-Announces-Second-Quarter-2026-Results/default.aspx',
        'title':'Zoetis Q2 2026 results and revised FY2026 guidance',
        'published_at':'2026-08-06', 'period':'Q2 2026 and FY2026 guidance'}],
    boot_note='2026-10-23 primary review: H1 OCF 1,056m less capex 227m = 829m; '
        'recast H1 2025 FCF 796m. Removal of the foreign reporting lag retrospectively '
        'changed H1 2025 OCF from 1,073m to 1,120m; do not mix with original FY2025 in a TTM. '
        'July31 outstanding shares 413.223602m; June30 414.154046m is a different date. '
        'FY2026 adjusted EPS guide 6.15-6.25, GAAP 5.55-5.65; US companion revenue fell 11%. '
        'H1 dividends plus cash buybacks 1,637m exceed 829m FCF. Annual normalized cash and '
        'category evidence remain open. Legacy total 4.55 is unchanged and unapproved. '
        'No new DCF or verified insider-buying conclusion.'),
'IBST': dict(yf='IBST.L', fcf=None, shares=None, r=.080, cur='GBp', deliver=None, dl='', sub=None, pr=2.5, dil=6.0, clock='CLOCK',ins='REGIME',  held=False, sector='Materials',  built='exact', sanity=(50,400), score_fixed=3.7, na='free cash flow negative (-7m) in a UK housing downturn'),
'NFLX': dict(yf='NFLX', fcf=11152.0, shares=4163.94, r=0.08, cur='USD', deliver=24.0, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(8.5, 7.5, 9.0, 8.0, 5.0, 6.0), pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', sanity=(32.54, 249.72),
    normalization_status='REVIEW_REQUIRED', financial_unit='USD million',
    boot_note='2026-10-14 source review: USD11,152m is rounded reported TTM OCF minus PPE to2026-06-30, not normalized FCF. It includes a USD2,800m WBD termination receipt; H1 also includes USD729m non-routine Brazil non-income-tax payments. Cash-tax and sustainable normalization remain unresolved. 4,163.94m shares rounds the June30 outstanding count. Revenue24% is not a cash-flow forecast.',
    financial_period='2025-07-01/2026-06-30',
    financial_published_at='2026-07-17',
    cash_flow_basis='OCF_MINUS_CAPEX',
    fcf_ttm=11152.005,
    fcf_reconciliation={'fy2025': {'ocf': 10149.273, 'capex': 688.22},
     'ytd2025_6m': {'ocf': 5212.457, 'capex': 284.166},
     'ytd2026_6m': {'ocf': 7034.017, 'capex': 414.774}},
    shares_asof='2026-06-30',
    shares_basis='ISSUED_AND_OUTSTANDING',
    shares_source_url='https://www.sec.gov/Archives/edgar/data/1065280/000106528026000212/nflx-20260630.htm',
    financial_sources=[{'url': 'https://www.sec.gov/Archives/edgar/data/1065280/000106528026000034/nflx-20251231.htm',
      'title': 'FY2025 Form 10-K',
      'published_at': '2026-01-23',
      'period': 'FY2025'},
     {'url': 'https://www.sec.gov/Archives/edgar/data/1065280/000106528026000212/nflx-20260630.htm',
      'title': 'Q2 2026 Form 10-Q',
      'published_at': '2026-07-17',
      'period': 'H1 2026 andH1 2025; shares2026-06-30'}],
),
'AMD': dict(name='Advanced Micro Devices', yf='AMD', fcf=8403.0, shares=1632.48, r=0.08, cur='USD', deliver=60.2, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(9.5, 6.0, 9.0, 9.5, 5.0, 1.0), pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(94.11, 1317.04)),
'GOOGL': dict(yf='GOOGL', fcf=53273.0, shares=12229.93, r=0.08, cur='USD', deliver=27.4, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(8.5, 9.0, 6.0, 8.0, 5.0, 9.0), pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(122.07, 817.22)),
'INTU': dict(name='Intuit', yf='INTU', fcf=8617.0, shares=267.24, r=0.08, cur='USD', deliver=13.9, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(7.0, 7.5, 9.5, 8.0, 5.0, 9.0), pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(126.42, 1378.34)),
'CLX': dict(name='Clorox', yf='CLX', fcf=405.0, shares=120.94, r=0.08, cur='USD', deliver=-5.4, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(2.0, 6.0, 6.0, 3.0, 5.0, 9.0), pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(39.56, 257.8)),
'GIS': dict(name='General Mills', yf='GIS', fcf=1626.3, shares=534.69, r=0.08, cur='USD', deliver=-5.4, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(2.0, 6.0, 6.0, 9.5, 5.0, 9.0), pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(15.59, 99.42)),
'O': dict(yf='O', fcf=4166.2, shares=946.22, r=0.08, cur='USD', deliver=13.3, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=(7.0, 9.5, 9.5, 1.5, 5.0, 9.0), pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Real Estate', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(26.58, 135.88)),
# --- added by add_ticker.py: alphabetical, so parallel additions rarely conflict ---
'3750': dict(share_count_override=dict(shares=4598930642., asof='2026-11-30', basis='A_AND_H_SHARES_EX_TREASURY'),
    yf='3750.HK', fcf=59760.8, shares=4598.93, r=0.08, cur='HKD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(145.7, 1589.0), name='Contemporary Amperex Technology Co., Limited',
    financial_sources=[{'url':'https://www1.hkexnews.hk/listedco/listconews/sehk/2026/1020/2026102001315.pdf','title':'CATL 2026 third quarterly report','period':'2026-09-30'},
        {'url':'https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0310/2026031000039.pdf','title':'CATL annual results announcement FY2025','period':'2025-12-31'},
        {'url':'https://www1.hkexnews.hk/listedco/listconews/sehk/2026/1202/2026120202049.pdf','title':'CATL monthly return, November 2026','period':'2026-11-30'}],
    boot_note='2026-12-09 issuer check: TTM-Sep-2026 FCF RMB 59,760.8m = OCF 114,185.0m (FY25 133,220.0 - 9M25 80,660.4 + 9M26 61,625.5) '
        '- cash capex 54,424.3m (42,344.6 - 30,087.8 + 42,167.5); matches the Yahoo draft. Statements are RMB, the H line quotes HKD; the build converts at its dated FX rate. '
        '9M26 OCF fell 23.6% while capex rose 40%: 9M FCF RMB 19.5bn vs 50.6bn, so the TTM still leans on a strong Q4 2025. '
        '9M26 revenue RMB 442.1bn (+56.2%), net profit to shareholders 64.5bn (+31.6%). Shares: 4,380,630,342 A ex 28,319,044 treasury + 218,300,300 H at 30 Nov 2026 (gross 4,627.25m included treasury). '
        'H shares trade at a large premium to the A line; the model values the H quote.'),
'ALKS': dict(yf='ALKS', fcf=227.4, shares=168.044, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(22, 170), name='Alkermes plc', boot_note='2026-12-29 hand row from the 10-K FY2025 and 10-Q Q3 2026 (owner request; the add-ticker batch could not include it). FCF TTM USD 227.4m = operating cash flow 243.0 - capex 15.6, before stock pay of 120.5, which the valuation deducts. Shares 168.04m on 30 Oct 2026; Q3 diluted average 176.4m. The TTM contains Avadel deal costs: 9M operating cash 72.9 vs 350.7. Debt 1,498 vs cash 631 at 30 Sep 2026. Diluted shares +4.7% on the year. sub left empty: qualitative scores not reviewed. Insider activity not checked.'),
'APD': dict(yf='APD', fcf=476.8, shares=222.69, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 4.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(121.17, 650.58), name='Air Products and Chemicals, Inc.', midcycle=True),
'AQN': dict(yf='AQN', fcf=None, shares=769.97, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 1.5, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Utilities', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.45, 14.22), name='Algonquin Power & Utilities Corp.', na='FCF non-positive (-33.4m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'AXTI': dict(name='AXT Inc.', yf='AXTI', fcf=None, shares=65.722, r=.105, cur='USD', deliver=None, dl='', sub=None, pr=None, dil=1.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(8,150),
    na='FCF after stock pay is positive only because customers paid in advance; NGV disabled until a sustainable cash flow is shown.',
    boot_note=('2026-12-29 hand row from the 10-K FY2025 and the 10-Q Q3 2026 (owner request). FCF = operating cash flow - PP&E - stock-based compensation: '
        'FY2023 -10.6 | FY2024 -21.0 | FY2025 -22.1 | 9M 2026 +75.3 USDm, of which 82.4 is the rise in customer advances (0.1 to 82.5), so fcf stays empty. '
        'Shares 65.72m on 4 Nov 2026. Export of indium phosphide needs Chinese permits. sub left empty: qualitative scores not reviewed. Insider activity not checked.')),
'AAOI': dict(yf='AAOI', fcf=None, shares=90.77, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': 9.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(13.4, 467.34), name='Applied Optoelectronics, Inc.', na='FCF non-positive (-884.0m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'ABM': dict(yf='ABM', fcf=312.3, shares=58.66, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(18.48, 112.52), name='ABM Industries Incorporated'),
'ACEL': dict(yf='ACEL', fcf=105.5, shares=80.25, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.3, 28.31), name='Accel Entertainment, Inc.'),
'ADT': dict(name='ADT Inc. (Thrive takeover watch)', yf='ADT', cur='USD',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    sector='Services', built='watch', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='PRIMARY_REVIEW_ONLY', cash_flow_basis='PENDING_CASH_ACQUISITION',
    cash_offer=dict(price=10.00, reference_close=6.87, reviewed='2026-11-22',
        source='https://investor.adt.com/News--Events/news/news-details/2026/ADT-to-be-Acquired-by-Thrive-Holdings-in-15-3-Billion-Transaction/'),
    na='Special situation. Monitor the pending Thrive acquisition at USD 10 per share and reassess standalone valuation if the agreement changes.',
    financial_sources=[{
        'url':'https://www.sec.gov/Archives/edgar/data/1703056/000170305626000116/adt-20260930.htm',
        'title':'ADT Q3 2026 Form 10-Q', 'period':'2026-09-30'
    }],
    boot_note='2026-11-22 review: issuer-defined trailing FCF of approximately USD 1,133m includes dealer accounts and subscriber systems. The October 27 share count across both common classes was 730.531m.'),
'AEO': dict(yf='AEO', fcf=343.5, shares=167.67, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(7.05, 56.92), name='American Eagle Outfitters, Inc.'),
'ALC': dict(name='Alcon', yf='ALC', fcf=1589.0, shares=483.4, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 7.5, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(30.92, 175.28)),
'ALLE': dict(name='Allegion plc', yf='ALLE', cur='USD',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    sector='Industrials', built='watch', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='PRIMARY_REVIEW_ONLY', cash_flow_basis='PENDING_CASH_FLOW_NORMALIZATION',
    na='Quality watch. Reconcile cash tariff refunds and working capital before setting sustainable FCF per share.',
    financial_sources=[{
        'url':'https://www.sec.gov/Archives/edgar/data/1579241/000157924126000034/alle-20260930.htm',
        'title':'ALLE Q3 2026 Form 10-Q', 'period':'2026-09-30'
    }],
    boot_note='2026-11-22 review: reported trailing FCF was USD 739.9m. Q3 organic sales grew 7.2%. The USD 19.9m operating benefit includes both received and expected refunds.'),
'ALM': dict(name='Almirall', yf='ALM.MC', fcf=95.4, shares=217.61, r=0.08, cur='EUR', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 6.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(4.91, 27.96)),
'ALNY': dict(yf='ALNY', fcf=752.1, shares=133.94, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 9.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(71.7, 854.1), name='Alnylam Pharmaceuticals, Inc.'),
'ALTG': dict(yf='ALTG', fcf=64.2, shares=32.83, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 1.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.15, 17.38), name='Alta Equipment Group Inc.'),
'ALV': dict(yf='ALV', fcf=729.0, shares=72.01, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(49.58, 264.34), name='Autoliv, Inc.'),
'AMGN': dict(yf='AMGN', fcf=9581.0, shares=540.91, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(156.2, 967.98), name='Amgen Inc.'),
'AMTM': dict(yf='AMTM', fcf=474.0, shares=244.83, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 4.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(8.86, 76.22), name='Amentum Holdings, Inc.'),
'ANF': dict(yf='ANF', fcf=566.5, shares=41.72, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 8.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(34.84, 386.96), name='Abercrombie & Fitch Co.'),
'ANT': dict(name='Anthropic PBC', yf='ANT', fcf=4919.0, shares=13086.672591, r=0.08, cur='USD',
    deliver=1228.0, deliver_basis='REVENUE_PROXY', dl='revenue 9M26 vs 9M25 (PROXY)',
    sub=(10.0, 4.0, 5.5, 6.0, 1.0, 1.0), pr=None, dil=3.0, clock='CONC', ins='BUYING',
    held=False, sector='Technology', built='manual', fundamentals_refresh='PRIMARY_REVIEW_ONLY',
    financial_unit='USD million', financial_period='2026-01-01/2026-09-30',
    financial_published_at='2026-11-17', cash_flow_basis='LEVERED_FCF_PROXY',
    discount_rate_basis='COST_OF_EQUITY', normalization_status='REVIEW_REQUIRED',
    shares_asof='2026-11-17', shares_basis='CLASS_A_PLUS_N_AFTER_IPO_PER_S1A3_NO_GREENSHOE',
    sanity=(1, 400),
    reported_cash_flow={'ocf_9m2026': 6569.0, 'ppe_9m2026': 925.0,
        'leased_asset_prepayments_9m2026': 1955.0, 'fcf_9m2026': 3689.0,
        'fcf_annualized': 4919.0, 'revenue_9m2026': 33200.0, 'revenue_9m2025': 2500.0,
        'revenue_q3_2026': 17000.0, 'gaap_operating_income_9m2026': -1260.0,
        'pro_forma_cash': 213000.0, 'compute_commitments_total': 900900.0,
        'compute_commitments_to_2030': 451600.0, 'unrecognized_sbc': 24100.0},
    financial_sources=[{'url': 'https://www.sec.gov/Archives/edgar/data/2130357/000162828026074338/anthropicpbc-sx1ax3.htm',
        'title': 'Anthropic PBC Form S-1/A Amendment No. 3', 'published_at': '2026-11-17',
        'period': '9M2026 and 9M2025'}],
    boot_note='Inputs from the S-1/A No. 3 (17 Nov 2026). FCF = 9M26 operating cash flow $6,569m minus PP&E $925m '
       'and leased-asset prepayments $1,955m = $3,689m, annualized x4/3 = $4,919m; not normalized, and it '
       'excludes the $900.9bn compute commitments. Shares 13,086.7m Class A+N after the IPO, before the '
       'underwriters option and any further Amazon note conversion. Category scores are an analyst draft '
       '(see docs/analysis/ANT-2026-11-30.md); no approval recorded, so the rating stays REVIEW REQUIRED.'),
'APLD': dict(yf='APLD', fcf=None, shares=302.39, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.39, 101.45), name='Applied Digital Corporation', na='FCF non-positive (-4,455.4m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'APOG': dict(yf='APOG', fcf=95.2, shares=20.9, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(15.38, 101.76), name='Apogee Enterprises, Inc.'),
'ASH': dict(yf='ASH', fcf=251.0, shares=45.92, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 7.5, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(24.09, 159.0), name='Ashland Inc.', midcycle=True),
'ASO': dict(yf='ASO', fcf=330.8, shares=60.7, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(21.01, 148.04), name='Academy Sports and Outdoors, Inc.'),
'ASTS': dict(yf='ASTS', fcf=None, shares=311.35, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(11.25, 267.72), name='AST SpaceMobile, Inc.', na='FCF non-positive (-1,888.5m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'AWR': dict(yf='AWR', fcf=10.2, shares=39.64, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 4.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=3.5, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Utilities', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(34.75, 183.86), name='American States Water Company'),
'B': dict(name='Barrick Mining', yf='B', fcf=5188.0, shares=1645.88, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.5, 'c': 9.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=8.5, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(17.01, 109.38), midcycle=True),
'BBW': dict(name='Build-A-Bear Workshop', yf='BBW', fcf=24.5, shares=12.32, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 4.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(11.6, 144.38)),
'BB': dict(yf='BB', fcf=120.8, shares=584.02, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=7.0, clock='CONC', ins='SELLING', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5, 40), name='BlackBerry Limited', boot_note='2026-12-31 hand row from the 8-K results of FY2026 (Feb) and Q3 FY2027 (Nov) and the 10-Q (owner request). FCF TTM USD 120.8m = operating cash flow 133.1 - property and intangible purchases 12.3, before stock pay of 26.9, which the valuation deducts. It includes a 20.4m legal settlement booked but not yet paid. Diluted shares +0.1% on the year. Shares 584.02m on 15 Dec 2026; the 200m of 3% notes due 2029 convert into another 51.5m at 3.88 and are deep in the money. Cash and investments 461.8. sub left empty: qualitative scores not reviewed. Insiders: Form 4 sales by five officers on 21 Dec 2026.'),
'BBY': dict(yf='BBY', fcf=1768.0, shares=208.67, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(27.55, 215.08), name='Best Buy Co., Inc.'),
'BGS': dict(yf='BGS', fcf=99.5, shares=81.14, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(1.0, 12.76), name='B&G Foods, Inc.'),
'BILL': dict(yf='BILL', fcf=355.3, shares=86.05, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 9.0, 'b': 4.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(15.7, 133.16), name='BILL Holdings, Inc.'),
'BIRK': dict(yf='BIRK', fcf=316.3, shares=165.13, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(14.97, 101.46), name='Birkenstock Holding plc',
    financial_currency='EUR', financial_unit='USD million (converted from EUR)', financial_period='2025-07-01/2026-06-30',
    financial_published_at='2026-08-13', shares_asof='2026-12-08',
    fx_note='Birkenstock reports in EUR; the NYSE quote is USD. TTM FCF to 30 Jun 2026 is EUR 291.4m '
            '(operating cash flow 400.3 less PP&E 107.3 and intangibles 1.7: FY2025 plus 9M FY2026 less 9M FY2025), '
            'converted at EURUSD 1.08539 (8 Dec 2026) to USD 316.3m. The live analysis converts with its own dated FX rate.',
    normalization_note='IFRS 16: lease principal payments (TTM EUR 50.7m) sit in financing, so this FCF is higher than a '
            'US-GAAP-style figure (about EUR 240.7m after leases). Shares: Yahoo 165.13m; the Q3 FY2026 weighted count was '
            '181.5m and 12.76m shares were redeemed on 17 Aug 2026 (USD 500m), the rest from the accelerated repurchase.',
    financial_sources=[
        dict(title='Birkenstock Q3 FY2026 results (6-K EX-99.1)', period='2026-06-30',
             url='https://www.sec.gov/Archives/edgar/data/1977102/000119312526347762/birk-ex99_1.htm'),
        dict(title='Birkenstock FY2025 results (6-K EX-99.1)', period='2025-09-30',
             url='https://www.sec.gov/Archives/edgar/data/1977102/000119312525323615/birk-ex99_1.htm'),
        dict(title='Birkenstock secondary offering and share redemption closing (6-K)', period='2026-08-17',
             url='https://www.sec.gov/Archives/edgar/data/1977102/000119312526354080/project_cork_6-k_closing.htm')]),
'BKNG': dict(name='Booking Holdings', yf='BKNG', fcf=9539.0, shares=751.38, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.5, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(73.14, 441.61)),
'BLKB': dict(yf='BLKB', fcf=279.4, shares=36.98, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.0, 'b': 4.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(12.79, 129.28), name='Blackbaud, Inc.'),
'BLMN': dict(yf='BLMN', fcf=121.5, shares=85.75, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 1.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.6, 25.26), name="Bloomin' Brands, Inc."),
'BMRN': dict(yf='BMRN', fcf=554.3, shares=193.69, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 3.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(24.63, 141.96), name='BioMarin Pharmaceutical Inc.'),
'BNED': dict(yf='BNED', fcf=48.8, shares=34.76, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(3.63, 34.25), name='Barnes & Noble Education, Inc.'),
'CAE': dict(name='CAE Inc.', yf='CAE', fcf=689.6, shares=320.46, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 6.0, 'v': None, 'r': 4.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(11.38, 68.48)),
'CALY': dict(yf='CALY', fcf=485.7, shares=175.18, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.5, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.76, 40.56), name='Callaway Golf Company'),
'CART': dict(yf='CART', fcf=1210.0, shares=236.63, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 9.0, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(16.36, 124.0), name='Maplebear Inc.'),
'CAT': dict(yf='CAT', fcf=9616.0, shares=457.59, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(268.54, 2146.92), name='Caterpillar Inc.'),
'CBRS': dict(yf='CBRS', fcf=None, shares=243.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': None, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=None, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(38.92, 772.68), name='Cerebras Systems Inc.', na='FCF non-positive (-1,392.4m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'CCL': dict(yf='CCL', fcf=3176.0, shares=1335.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(10.73, 68.06), name='Carnival Corporation Ltd.'),
'CDE': dict(yf='CDE', fcf=1207.8, shares=1021.9, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.5, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.2, 55.54), name='Coeur Mining, Inc.', midcycle=True),
'CEG': dict(name='Constellation Energy', yf='CEG', fcf=309.0, shares=354.31, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 4.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=0.5, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Utilities', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(114.32, 761.56)),
'CHDN': dict(yf='CHDN', fcf=529.7, shares=68.55, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(36.54, 232.08), name='Churchill Downs Incorporated'),
'CHWY': dict(name='Chewy', yf='CHWY', fcf=609.7, shares=392.31, r=0.08, cur='USD', deliver=None, deliver_basis='UNSPECIFIED', dl='', sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='manual', share_count_override=dict(shares=392313154., asof='2026-11-01', basis='A_AND_B_SHARES_OUTSTANDING'), financial_sources=[{'url':'https://www.sec.gov/Archives/edgar/data/1766502/000162828026078019/chwyq32026exhibit991.htm', 'title':'Chewy Q3 FY2026 results (8-K EX-99.1, 9 Dec 2026)', 'period':'2026-11-01'}], boot_note='2026-12-10 manual add (Yahoo blocked in the authoring session): TTM to 1 Nov 2026 OCF 755.4m (492.0 + 263.4) - capex 145.7m = FCF 609.7m; SBC 298.6m (226.6 + 72.0) is deducted by the valuation from provider data. Shares = 215,834,925 A + 176,478,229 B on 1 Nov 2026.'),
'CNMD': dict(yf='CNMD', fcf=132.7, shares=29.8, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': 7.5}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(15.72, 109.6), name='CONMED Corporation'),
'COHR': dict(yf='COHR', fcf=None, shares=196.96, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 1.5, 'b': 7.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='BUYING', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(78.14, 880.0), name='Coherent Corp.', na='FCF non-positive (-1,840.8m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied', boot_note='2026-11-27 insider review (Form 4): open-market purchases by CEO Anderson 5,000 @ $199.48 (9 Nov), director Digirolomo 1,000 @ $222.885 (10 Nov) and director Pagliuca 251,910 shares for $49.87m (20, 23 and 24 Nov 2026; accessions 0000899140-26-001276, -001275, -001411, -001413). The insider-cluster backtest (backtests/insider_clusters.md) found no reliable edge, so this is information, not a buy signal.'),
'COKE': dict(yf='COKE', fcf=552.2, shares=66.56, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(71.42, 457.18), name='Coca-Cola Consolidated, Inc.'),
'COST': dict(yf='COST', fcf=9382.0, shares=443.77, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(426.25, 2247.34), name='Costco Wholesale Corporation'),
'CPB': dict(yf='CPB', fcf=678.0, shares=298.97, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 3.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(9.3, 59.98), name="The Campbell's Company"),
'CRH': dict(yf='CRH', fcf=2540.0, shares=665.23, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(39.31, 263.1), name='CRH plc', midcycle=True),
'CROX': dict(yf='CROX', fcf=754.0, shares=45.73, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(37.56, 335.98), name='Crocs, Inc.'),
'CRSR': dict(yf='CRSR', fcf=114.3, shares=109.25, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 8.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.24, 29.96), name='Corsair Gaming, Inc.'),
'CRTO': dict(yf='CRTO', fcf=131.8, shares=49.28, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(6.97, 53.46), name='Criteo S.A.'),
'CSCO': dict(name='Cisco Systems', yf='CSCO', fcf=12767.0, shares=3942.59, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(35.55, 260.74)),
'CTSH': dict(yf='CTSH', fcf=2363.0, shares=447.03, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(18.54, 174.06), name='Cognizant Technology Solutions Corporation'),
'CTVA': dict(name='Corteva (Crop Protection)', yf='CTVA', cur='USD',
    fcf=None, shares=667.323, shares_asof='2026-11-05', shares_basis='ISSUER_COMMON_OUTSTANDING',
    deliver=None, deliver_basis='UNSPECIFIED', dl='', sub=None, pr=None, dil=None,
    clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', midcycle=True, sanity=(4.77,29.24),
    built='primary-review', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='PRIMARY_REVIEW_ONLY',
    primary_perimeter_since='2026-10-01', cash_flow_basis='CROP_PROTECTION_CARVE_OUT',
    na='New Corteva crop protection. Sustainable cash flow after the Vylor separation remains open.'),
'CZR': dict(yf='CZR', fcf=564.0, shares=203.81, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 1.5, 'v': None, 'r': 4.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(8.93, 61.76), name='Caesars Entertainment, Inc.'),
'DECK': dict(yf='DECK', fcf=1052.6, shares=133.48, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(37.81, 244.58), name='Deckers Outdoor Corporation'),
'DHR': dict(yf='DHR', fcf=5727.0, shares=703.53, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(80.46, 485.6), name='Danaher Corporation'),
'DINO': dict(name='HF Sinclair', yf='DINO', fcf=1636.0, fcf_ttm=3232.0, shares=171.371, r=.105, cur='USD', deliver=None, dl='n/a - see note', sub=None, pr=None, dil=6.0, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='mid-cycle', midcycle=True, sanity=(30,200),
    boot_note=('2026-12-26 hand row from the 10-K FY2025, FY2023 and the 10-Q Q3 2026 (scanner coupling; Yahoo gave no usable cash flow). '
        'Refiner and logistics: FCF = operating cash flow (turnaround spending is inside it) - PP&E additions (incl. HEP before its Dec 2023 merger) - equity-based pay. '
        'FY2022 3,223 | FY2023 1,871 | FY2024 617 | FY2025 833 USDm; fcf = FY2022-25 mean 1,636 (contains the 2022 crack-spread peak; FY2024-25 mean 725). '
        'TTM to Q3 2026 3,232 (9M OCF 3,751 vs 1,307) is a margin event, not the base. Shares 171.37m on 22 Oct 2026; cash 3,333 vs debt 2,800 at 30 Sep 2026. '
        'sub left empty: qualitative scores not reviewed. Insider activity not checked.')),
'DLO': dict(name='DLocal', yf='DLO', fcf=388.4, shares=286.47, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 9.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.32, 32.3)),
'DOC': dict(yf='DOC', fcf=1270.5, shares=689.54, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 9.5, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Real Estate', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(7.85, 45.9), name='Healthpeak Properties, Inc.'),
'DOCU': dict(yf='DOCU', fcf=1198.3, shares=185.27, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 9.5, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(20.08, 186.68), name='DocuSign, Inc.'),
'DT': dict(yf='DT', fcf=578.7, shares=286.94, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 9.0, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(15.82, 132.6), name='Dynatrace, Inc.'),
'DXC': dict(yf='DXC', fcf=781, shares=155.471, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(4.5, 45), name='DXC Technology Company', boot_note='2026-12-29 hand row from the 10-K FY2026 (Mar) and 10-Q Q2 FY2027 (owner request; the add-ticker batch could not include it). FCF TTM USD 781.0m = operating cash flow 1,288.0 - capex 507.0, before stock pay of 73.0, which the valuation deducts. Capex includes software and transition/transformation contract costs. Revenue is shrinking about 4% a year; asset-financing and finance-lease repayments (about 146 a year) are not deducted here. Shares 155.47m on 19 Oct 2026. Debt 3,059 vs cash 1,599. Diluted shares -9.6% on the year. sub left empty: qualitative scores not reviewed. Insider activity not checked.'),
'DXCM': dict(yf='DXCM', fcf=1731.8, shares=372.95, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.5, 'b': 8.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(28.36, 185.18), name='DexCom, Inc.'),
'EFOR': dict(yf='EFOR', fcf=195.6, shares=41.1, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': None, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31']}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(8.45, 109.88), name='Everforth (formerly ASGN)'),
'ELE': dict(name='Endesa', yf='ELE.MC', fcf=1984.0, shares=1014.65, r=0.08, cur='EUR', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Utilities', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(14.89, 90.1)),
'ELV': dict(yf='ELV', fcf=6514.0, shares=216.06, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': None, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': None, 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(137.42, 901.38), name='Elevance Health, Inc.'),
'EMBC': dict(yf='EMBC', fcf=164.6, shares=55.6, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 3.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(1.38, 26.89), name='Embecta Corp.'),
'ENR': dict(yf='ENR', fcf=227.5, shares=68.94, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(7.88, 58.52), name='Energizer Holdings, Inc.'),
'ENS': dict(name='EnerSys', yf='ENS', fcf=717.3, shares=36.07, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(65.5, 488.6)),
'ENTG': dict(yf='ENTG', fcf=616.0, shares=152.8, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(48, 370), name='Entegris, Inc.', boot_note='2026-12-29 hand row from the 10-K FY2025 and 10-Q Q3 2026 (owner request; the add-ticker batch could not include it). FCF TTM USD 616.0m = operating cash flow 798.0 - capex 182.0, before stock pay of 73.7, which the valuation deducts. 9M capex halved (124 vs 241), which lifts the TTM. Shares 152.8m on 26 Oct 2026. Debt 3,261 vs cash 357. Diluted shares +1.1% on the year. sub left empty: qualitative scores not reviewed. Insider activity not checked.'),
'EPD': dict(yf='EPD', fcf=4807.0, shares=2156.6, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(15.77, 80.34), name='Enterprise Products Partners L.P.', midcycle=True),
'ETN': dict(yf='ETN', fcf=3795.0, shares=388.5, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(150.71, 956.0), name='Eaton Corporation plc'),
'ETSY': dict(yf='ETSY', fcf=564.8, shares=86.21, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(22.0, 195.7), name='Etsy, Inc.'),
'FBIN': dict(yf='FBIN', fcf=554.6, shares=118.48, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(16.17, 129.68), name='Fortune Brands Innovations, Inc.'),
'FICO': dict(name='Fair Isaac', yf='FICO', fcf=1034.4, shares=21.38, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.5, 'c': 9.5, 'b': 4.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(293.02, 3717.82)),
'FISV': dict(yf='FISV', fcf=3158.0, shares=532.05, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(21.93, 140.82), name='Fiserv, Inc.'),
'FLR': dict(yf='FLR', fcf=None, shares=128.18, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 1.5, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(19.67, 116.7), name='Fluor Corporation', na='FCF non-positive (-425.0m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'FNV': dict(name='Franco-Nevada', yf='FNV', fcf=891.4, shares=192.86, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.5, 'c': 9.5, 'b': None, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']}, pr=None, dil=7.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(94.24, 571.34), midcycle=True),
'FOXA': dict(yf='FOXA', fcf=None, shares=567.91, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(24.17, 152.78), name='Fox Corporation', na='Roku was acquired on 6 Nov 2026: the share count includes about 144.5m new shares, but the reported cash flow does not include Roku or the interest on about 10.4bn of new debt. NGV disabled until a combined report.', boot_note='2026-12-29 issuer check (8-K 6 and 13 Nov 2026). Fox-only TTM free cash flow to 30 Sep 2026 was 2,205m before stock pay. Next report covers the first weeks with Roku.'),
'GDDY': dict(name='GoDaddy', yf='GDDY', fcf=1743.8, shares=121.27, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.5, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(35.79, 266.68)),
'GE': dict(yf='GE', fcf=8018.0, shares=1033.35, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(134.46, 777.68), name='GE Aerospace'),
'GEHC': dict(yf='GEHC', fcf=1889.0, shares=452.14, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(29.38, 179.54), name='GE HealthCare Technologies Inc.'),
'GEN': dict(name='Gen Digital', yf='GEN', fcf=1764.0, shares=593.28, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.5, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(8.89, 63.3)),
'GIB': dict(name='CGI Inc.', yf='GIB-A.TO', fcf=2324.6, shares=207.08, r=0.08, cur='CAD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(41.67, 263.94)),
'GM': dict(yf='GM', fcf=605.0, shares=843.55, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': None, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(35.22, 187.4), name='General Motors Company'),
'GPN': dict(yf='GPN', fcf=None, shares=264.64, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 1.5, 'b': 3.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(30.58, 205.82), name='Global Payments Inc.', na='FCF non-positive (-169.0m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'GTLB': dict(yf='GTLB', fcf=248.7, shares=166.62, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 9.0, 'b': None, 'v': None, 'r': 4.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31']}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(9.36, 116.02), name='GitLab Inc.',
    # 2 Dec 2026 (user's go-ahead): TTM to 31 Oct 2026 from GitLab's own releases instead of Yahoo's TTM to 31 Jul.
    financial_unit='USD million', financial_period='2025-11-01/2026-10-31', financial_published_at='2026-12-01',
    reported_cash_flow={'ocf_ttm': 255.4, 'capex_ttm': 6.7, 'fcf_ttm': 248.7, 'sbc_ttm': 255.4,
        'fcf_after_sbc_ttm': -6.7, 'revenue_ttm': 1104.4, 'q4fy26': {'ocf': 45.757, 'capex': 3.973, 'sbc': 53.158},
        'm9fy27': {'ocf': 209.614, 'capex': 2.701, 'sbc': 202.269}},
    financial_sources=[
        {'url': 'https://www.sec.gov/Archives/edgar/data/1653482/000162828026076476/gitlab-ex99120261031fy27.htm',
         'title': 'GitLab Q3 FY2027 results (8-K EX-99.1)', 'published_at': '2026-12-01', 'period': '9M to 2026-10-31'},
        {'url': 'https://www.sec.gov/Archives/edgar/data/1653482/000162828026013795/gitlab-ex99120260131fy26.htm',
         'title': 'GitLab Q4 FY2026 results (8-K EX-99.1)', 'published_at': '2026-03-03', 'period': 'Q4 to 2026-01-31'}],
    deep_dive='earnings/gtlb-deep-dive-2026-12-01.html',
    boot_note='TTM to 31 Oct 2026: free cash flow $248.7m before stock-based compensation, -$6.7m after it '
              '(SBC $255.4m, 23% of revenue). fcf is the pre-SBC figure like the other drafted rows; the valuation '
              'cash flow deducts same-window SBC (AGENTS.md), so no positive no-growth value or Buy-up-to is expected.'),
'HCA': dict(yf='HCA', fcf=5973.0, shares=208.89, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(176.99, 1113.04), name='HCA Healthcare, Inc.'),
'HCC': dict(yf='HCC', fcf=132.3, shares=52.8, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(37.89, 222.84), name='Warrior Met Coal, Inc.', midcycle=True),
'HD': dict(yf='HD', fcf=15106.0, shares=997.85, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-10-31', '2026-07-31', '2026-04-30', '2026-01-31'], 'rev': ['TTM', '2026-10-31', '2026-07-31', '2026-04-30', '2026-01-31'], 'opinc': ['TTM', '2026-10-31', '2026-07-31', '2026-04-30', '2026-01-31'], 'ebitda': ['TTM', '2026-10-31', '2026-07-31', '2026-04-30', '2026-01-31'], 'netdebt': '2026-10-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(138.57, 795.26), name='The Home Depot, Inc.'),
'HIMS': dict(name='Hims & Hers Health', yf='HIMS', fcf=61.6, shares=233.31, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 4.0, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(6.87, 85.4)),
'HLF': dict(yf='HLF', fcf=337.1, shares=104.9, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.2, 40.8), name='Herbalife Ltd.'),
'HLT': dict(yf='HLT', fcf=1839.0, shares=222.5, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.5, 'c': 9.5, 'b': 3.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(142.55, 762.68), name='Hilton Worldwide Holdings Inc.'),
'HPQ': dict(yf='HPQ', fcf=3881.0, shares=885.81, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(8.78, 72.46), name='HP Inc.'),
'ICFI': dict(yf='ICFI', fcf=186.4, shares=17.94, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(29.42, 201.26), name='ICF International, Inc.'),
'IMMR': dict(yf='IMMR', fcf=61.1, shares=33.32, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.62, 19.22), name='Immersion Corporation'),
'INGR': dict(yf='INGR', fcf=346.0, shares=62.29, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 4.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(43.45, 246.98), name='Ingredion Incorporated'),
'INMD': dict(name='InMode', yf='INMD', fcf=82.5, shares=57.54, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 9.0, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(6.36, 33.34)),
'IREN': dict(yf='IREN', fcf=None, shares=424.36, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='AI Infra', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.67, 141.41), name='IREN Limited', na='FCF non-positive (-6,572.4m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'ITRI': dict(yf='ITRI', fcf=367.5, shares=43.86, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(35, 265), name='Itron, Inc.', boot_note='2026-12-29 hand row from the 10-K FY2025 and 10-Q Q3 2026 (owner request; the add-ticker batch could not include it). FCF TTM USD 367.5m = operating cash flow 394.9 - capex 27.4, before stock pay of 59.2, which the valuation deducts. Shares 43.86m on 23 Oct 2026. Debt 1,577 vs cash 840 at 30 Sep 2026. Diluted shares -4.8% on the year. sub left empty: qualitative scores not reviewed. Insider activity not checked.'),
'KHC': dict(yf='KHC', fcf=3532.0, shares=1183.83, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(10.52, 56.18), name='The Kraft Heinz Company'),
'KMB': dict(yf='KMB', fcf=1944.0, shares=613.68, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(46.21, 233.64), name='Kimberly-Clark Corporation'),
'KMX': dict(yf='KMX', fcf=1146.1, shares=140.93, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 4.0, 'b': 1.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(17.58, 130.56), name='CarMax, Inc.'),
'KSS': dict(yf='KSS', fcf=1034.0, shares=110.97, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 3.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.69, 57.56), name="Kohl's Corporation"),
'KTB': dict(yf='KTB', fcf=410.1, shares=54.61, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(28.09, 177.92), name='Kontoor Brands, Inc.'),
'LCII': dict(yf='LCII', fcf=259.7, shares=24.31, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(38.79, 319.32), name='LCI Industries'),
'LDOS': dict(yf='LDOS', fcf=1959.0, shares=121.99, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(49.43, 410.0), name='Leidos Holdings, Inc.'),
'LMT': dict(name='Lockheed Martin', yf='LMT', fcf=8381.0, shares=231.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(218.62, 1384.0)),
'LOAR': dict(yf='LOAR', fcf=118.5, shares=93.69, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 4.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(26.58, 164.98), name='Loar Holdings Inc.'),
'LUNR': dict(yf='LUNR', fcf=None, shares=177.39, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(4.0, 93.5), name='Intuitive Machines, Inc.', na='FCF non-positive (-135.4m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'LYB': dict(yf='LYB', fcf=1800.0, fcf_ttm=2414.0, shares=323.24, r=0.10, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(21.0, 167.88), name='LyondellBasell Industries N.V.', midcycle=True,
    boot_note='Mid-cycle FCF 1,800 = 9M 2026 FCF (OCF 2,199 - capex 842 = 1,357, 10-Q Q3 2026) annualised; the Yahoo TTM 2,414 includes Q3/Q4 working-capital releases and capex cut to ~1.1bn/yr, so it is not used. Dividend recalibrated Feb 2026 from 1.37 to 0.69/qtr (224m/qtr). Sept 30 2026: cash 3,227, debt 12,331 (ST 247, current LTD 891, LTD 11,193). Refining discontinued (Houston closed Feb 2025); four European assets sold May 2026 (9M loss on sale 734). r=10% as for the other mid-cycle commodity rows. Q3 OCF 1.7bn included a working-capital release.',
    financial_sources=[{'url': 'https://www.sec.gov/Archives/edgar/data/0001489393/000148939326000067/a2026q3ex991_pressrelease.htm',
      'title': 'Q3 2026 earnings release (8-K EX-99.1)', 'published_at': '2026-10-30', 'period': 'Q3 2026'},
     {'url': 'https://www.sec.gov/Archives/edgar/data/0001489393/000148939326000070/lyb-20260930.htm',
      'title': 'Q3 2026 Form 10-Q', 'published_at': '2026-10-30', 'period': '9M ended 2026-09-30'}]),
'MA': dict(yf='MA', fcf=15430, shares=871.176, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(232.26, 1372.0), name='Mastercard Incorporated', boot_note='2026-12-29 hand row from the 10-K FY2025 and 10-Q Q3 2026 (owner request; the add-ticker batch could not include it). FCF TTM USD 15,430.0m = operating cash flow 16,861.0 - capex 1,431.0, before stock pay of 637.0, which the valuation deducts. Capex includes capitalized software. Payment network, not a lender: sector as CPAY/PYPL. Shares: 864.66m class A + 6.52m class B on 26 Oct 2026. Debt 23,938 vs cash 10,147. 9M operating cash fell 6%. Diluted shares -3.2% on the year. sub left empty: qualitative scores not reviewed. Insider activity not checked.'),
'MCHP': dict(yf='MCHP', fcf=1455.4, shares=544.22, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(26.71, 211.82), name='Microchip Technology Incorporated'),
'MCO': dict(yf='MCO', fcf=2977, shares=172.4, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Info Svcs', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(201.14, 1093.76), name="Moody's Corporation", boot_note='2026-12-29 hand row from the 10-K FY2025 and 10-Q Q3 2026 (owner request; the add-ticker batch could not include it). FCF TTM USD 2,977.0m = operating cash flow 3,329.0 - capex 352.0, before stock pay of 233.0, which the valuation deducts. Ratings and analytics: sector as SPGI. Shares 172.4m on 30 Sep 2026. Debt 6,911 vs cash 1,513. Diluted shares -3.5% on the year. sub left empty: qualitative scores not reviewed. Insider activity not checked.'),
'MD': dict(yf='MD', fcf=209.6, shares=78.12, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(8.61, 67.48), name='Pediatrix Medical Group, Inc.'),
'MDLN': dict(yf='MDLN', fcf=1895.0, shares=898.28, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(15.69, 101.75), name='Medline Inc.'),
'MELI': dict(yf='MELI', fcf=1206.0, shares=50.7, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': None, 'b': 4.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(666.77, 4684.0), name='MercadoLibre, Inc.'),
'MGNI': dict(yf='MGNI', fcf=224.1, shares=143.56, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 9.0, 'b': 8.0, 'v': None, 'r': 4.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.41, 67.8), name='Magnite, Inc.'),
'MH': dict(yf='MH', fcf=112.5, shares=191.32, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(4.47, 34.64), name='McGraw Hill, Inc.'),
'MHK': dict(yf='MHK', fcf=891.5, shares=58.133, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(48, 365), name='Mohawk Industries, Inc.', boot_note='2026-12-29 hand row from the 10-K FY2025 and 10-Q Q3 2026 (owner request; the add-ticker batch could not include it). FCF TTM USD 891.5m = operating cash flow 1,357.4 - capex 465.9, before stock pay of 30.1, which the valuation deducts. Cyclical: the TTM is above the three-year average (operating cash about 1,170 a year). Shares 58.13m on 29 Oct 2026. Debt 1,783 vs cash 817. Diluted shares -3.7% on the year. sub left empty: qualitative scores not reviewed. Insider activity not checked.'),
'MKC': dict(yf='MKC', fcf=925.9, shares=269.06, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(21.62, 144.82), name='McCormick & Company, Incorporated'),
'MNDY': dict(name='monday.com', yf='MNDY', fcf=294.6, shares=42.27, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 9.0, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(28.75, 339.52)),
'MO': dict(name='Altria', yf='MO', fcf=9071.0, shares=1663.44, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.5, 'c': 9.5, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(27.35, 159.62)),
'MOH': dict(yf='MOH', fcf=238.0, shares=52.2, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 9.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(60.53, 489.78), name='Molina Healthcare, Inc.',
    financial_unit='USD million', financial_period='2025-10-01/2026-09-30', financial_published_at='2026-10-22',
    shares_asof='2026-10-16',
    normalization_note='Checked against the 10-Q and 10-K. TTM FCF USD 238m = FY2025 (-535 operating cash flow, 101 capex) '
            'plus 9M 2026 (629, 94) less 9M 2025 (-237, 102). Shares 52.2m on 16 Oct 2026, up from 51m at '
            'Dec 2025: no repurchases in 2026 (USD 1.0bn in 9M 2025), so dilution 3.5 and shareholder returns 1.0 '
            'are correct. Cash flow swings with Medicaid receivables and government payables (FY2023 1,578, '
            'FY2024 544, FY2025 -636), so the TTM figure is not a normalized level; 9M 2026 net income fell to '
            'USD 112m from 632m.',
    financial_sources=[
        dict(title='Molina Healthcare Form 10-Q, quarter ended 30 Sep 2026', period='2026-09-30',
             url='https://www.sec.gov/Archives/edgar/data/1179929/000117992926000045/moh-20260930.htm'),
        dict(title='Molina Healthcare Form 10-K 2025', period='2025-12-31',
             url='https://www.sec.gov/Archives/edgar/data/1179929/000117992926000005/moh-20251231.htm')]),
'MP': dict(yf='MP', fcf=None, shares=178.27, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': 1.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(15.95, 153.6), name='MP Materials Corp.', midcycle=True, na='FCF non-positive (-537.3m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'MTCH': dict(yf='MTCH', fcf=1139.8, shares=227.53, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.5, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(14.4, 93.34), name='Match Group'),
'MU': dict(name='Micron Technology', yf='MU', fcf=58963.0, shares=1131.42, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.5, 'c': 9.5, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(96.29, 2510.0)),
'NATL': dict(yf='NATL', fcf=276.0, shares=73.94, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(17.97, 100.92), name='NCR Atleos Corporation'),
'NIQ': dict(yf='NIQ', fcf=223.0, shares=295.33, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(3.96, 43.03), name='NIQ Global Intelligence plc'),
'NRG': dict(name='NRG Energy', yf='NRG', fcf=316.0, shares=210.21, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=2.0, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Utilities', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(39.83, 379.92)),
'NTAP': dict(yf='NTAP', fcf=1650.0, shares=196.42, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(46.85, 481.74), name='NetApp, Inc.'),
'NTRA': dict(yf='NTRA', fcf=32.0, shares=145.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 4.0, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=2.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(90.5, 874.82), name='Natera, Inc.'),
'NXST': dict(yf='NXST', fcf=1290.0, shares=30.82, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(76.58, 508.6), name='Nexstar Media Group, Inc.'),
'ODFL': dict(yf='ODFL', fcf=1173.7, shares=206.04, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(78.0, 504.06), name='Old Dominion Freight Line, Inc.'),
'HAG': dict(yf='HAG.DE', fcf=266.0, shares=115.5, r=0.08, cur='EUR', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(25, 395), name='HENSOLDT AG', boot_note='2027-01-01 hand row from issuer releases (owner request). fcf = 2026 guide: revenue 2,800m x 19% adjusted EBITDA margin x 50% cash conversion = 266m, adjusted and helped by customer advances. 115,500,000 votes (notice of 29 Dec 2026). sub left empty: qualitative scores not reviewed.'),
'SYM': dict(yf='SYM', fcf=595.9, shares=605.70, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=2.0, clock='CONC', ins='MIXED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(7, 125), name='Symbotic Inc.', share_count_override=dict(shares=605703440., asof='2026-11-20', basis='CLASS_A_V1_V3_OUTSTANDING'), boot_note='2027-01-01 hand row from the FY2026 10-K and release (owner request). All classes count, because the cash flow is that of the whole partnership: A 130,791,113 + V-1 71,353,131 + V-3 403,559,196 on 20 Nov 2026. FY2026 FCF 595.9m is before stock pay of 181.3m and includes a 498.8m rise in deferred revenue (customer prepayments). Insiders since July: one director bought 3.2m, others sold about 7m. sub left empty.'),
'FCX': dict(yf='FCX', fcf=1734.0, fcf_ttm=2673.0, shares=1434.94, r=0.105, cur='USD', deliver=None, dl='n/a - see note', sub=None, pr=None, dil=5.5, clock='CONC', ins='SELLING', held=False, sector='Materials', built='mid-cycle', normalization_status='REVIEW_REQUIRED', midcycle=True, sanity=(14, 225), name='Freeport-McMoRan Inc.', boot_note='2027-01-01 hand row from the Q3 2026 and Q4 2025 releases (owner request). fcf = mean of FY2024 (7,160 - 4,808) and FY2025 (5,610 - 4,494), consolidated and before payouts to minorities (1,833m and 1,274m), so the equity cash is much lower; FCX owns 48.76% of Grasberg. Copper price is high (6.54 USD/lb in Q3): TTM is not a base. Insiders sold about 8.4m since July 2026, no open-market buys found. sub left empty.'),
'DR0': dict(yf='DR0.DE', fcf=23.9, shares=4.707, r=0.105, cur='EUR', deliver=None, dl='n/a - see note', sub=None, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Energy', built='mid-cycle', normalization_status='REVIEW_REQUIRED', midcycle=True, sanity=(16, 260), name='Deutsche Rohstoff AG', boot_note='2027-01-01 hand row from issuer releases (owner request). fcf = company operative FCF of FY2025 (FY2024: -40.7m); 2026 drilling of about 330m exceeds the oil and gas EBITDA of about 270m. Profit of 9M 2026 (200.1m) contains about 160m EBITDA from Almonty share sales. Dividend-bearing shares 4,706,735 on 3 Aug 2026. sub left empty.'),
'ALAB': dict(yf='ALAB', fcf=344.7, shares=174.78, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=3.5, clock='CONC', ins='SELLING', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(48, 770), name='Astera Labs, Inc.', boot_note='2027-01-01 hand row from the Q3 2026 and Q4 2025 releases and the Q3 10-Q (owner request). TTM to 30 Sep 2026: OCF 436.7m (319.3 + 341.5 - 224.0) less capex 92.1m (37.5 + 73.4 - 18.9) = FCF 344.7m, before stock pay of 236.9m. 174,782,075 shares on 31 Oct 2026; company guides 187m diluted. Customer A was 53% of Q3 revenue. Insiders sold about 300m since July 2026 (10b5-1 plans and tax sales on vesting), no open-market buys. sub left empty: qualitative scores not reviewed.'),
'MXL': dict(yf='MXL', fcf=None, shares=91.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=4.2, clock='CONC', ins='SELLING', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(10, 172), name='MaxLinear, Inc.', na='FCF negative (TTM -26.0m from SEC filings, before stock pay of 86.9m); NGV intentionally disabled until a model-appropriate metric is supplied', boot_note='2027-01-01 hand row from the FY2025 and Q3 2026 8-K results and the 10-Q (owner request). TTM operating cash flow -7.2, equipment 13.4, intangibles 5.4; wafer prepayments and inventory absorbed cash. Shares 91.00m on 15 Oct 2026, 99.7m diluted in the Q4 guide; dil = basic average Q3 2026 against Q3 2025. Two trusts of children of the CEO (independent trustee, reported on the CEO Form 4, ownership disclaimed) sold 591,454 shares on 14-17 Aug 2026; no buys. Silicon Motion arbitration open, amount unknown. sub left empty: qualitative scores not reviewed.'),
'IONQ': dict(yf='IONQ', fcf=None, shares=464.96, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=0.5, clock='CONC', ins='SELLING', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(6, 130), name='IonQ, Inc.', na='FCF negative (TTM -688.5m from SEC filings, before stock pay of 523.9m); NGV intentionally disabled until a model-appropriate metric is supplied', boot_note='2027-01-01 hand row from the FY2025 and Q3 2026 8-K results and the 10-Q (owner request). TTM operating cash flow -644.8, equipment 43.7. Shares 464.96m on 18 Dec 2026 (prospectus supplement of 22 Dec), +28% since year-end 2025; 29.5m pre-funded warrants come on top. The Q3 net income of 564.0m is a non-cash warrant gain. SkyWater is consolidated from 31 Jul 2026, so growth is not organic. sub left empty: qualitative scores not reviewed.'),
'OKLO': dict(name='Oklo', yf='OKLO', fcf=None, shares=195.29, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Utilities', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(9.27, 233.96), na='FCF non-positive (-452.6m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'OMC': dict(yf='OMC', fcf=2863.3, shares=272.85, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(33.17, 193.2), name='Omnicom Group Inc.'),
'ORCL': dict(name='Oracle Corporation', yf='ORCL', cur='USD', sector='Technology',
    fcf=None, shares=None, r=0.08, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    built='primary-review', normalization_status='REVIEW_REQUIRED', sanity=None,
    na='Trailing cash after capital expenditures is negative.',
    deep_dive='earnings/orcl-scoreboard-2026-11-25.html',
    financial_sources=[dict(title='Oracle FY2027 Q1 Form 10-Q', period='2026-08-31',
        url='https://www.sec.gov/Archives/edgar/data/1341439/000119312526389274/orcl-20260831.htm')]),
'PAGP': dict(yf='PAGP', fcf=2249.0, shares=198.1, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(9.35, 57.92), name='Plains GP Holdings, L.P.', midcycle=True),
'PANW': dict(yf='PANW', fcf=4268.0, shares=821.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 9.5, 'b': 8.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-10-31', '2026-07-31', '2026-04-30', '2026-01-31'], 'rev': ['TTM', '2026-10-31', '2026-07-31', '2026-04-30', '2026-01-31'], 'opinc': ['TTM', '2026-10-31', '2026-07-31', '2026-04-30', '2026-01-31'], 'ebitda': ['TTM', '2026-10-31', '2026-07-31', '2026-04-30', '2026-01-31'], 'netdebt': '2026-10-31'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(69.79, 1007.0), name='Palo Alto Networks, Inc.'),
'PAYC': dict(yf='PAYC', fcf=654.6, shares=45.03, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(52.45, 550.44), name='Paycom Software, Inc.'),
'PAYO': dict(yf='PAYO', fcf=127.4, shares=340.92, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 7.5, 'b': 9.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.04, 14.52), name='Payoneer Global Inc.'),
'PAYX': dict(yf='PAYX', fcf=2016.7, shares=355.98, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.5, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(42.72, 255.96), name='Paychex, Inc.'),
'FPS': dict(name='Forgent Power Solutions', yf='FPS', cur='USD', sector='Industrials',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    built='primary-review', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='PRIMARY_REVIEW_ONLY', primary_inputs_only=True,
    cash_flow_basis='ISSUER_CONSOLIDATED_CASH_FLOW', sanity=None,
    na='Use consolidated cash flow per Class A equivalent. Historical Class A earnings cover only the post-IPO period.',
    financial_sources=[dict(title='Forgent FY2027 Q1 Form 10-Q', period='2026-09-30',
        url='https://www.sec.gov/Archives/edgar/data/2080126/000208012626000046/fps-20260930.htm')],
    deep_dive='earnings/fps-deep-dive-2026-11-25.html',
    boot_note='Electrical distribution equipment for data centers, utilities and industrial customers. Customer advances finance project inventory.'),
'JD': dict(name='JD.com', yf='JD', cur='USD', sector='Consumer Cyclical',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    built='primary-review', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='PRIMARY_REVIEW_ONLY', primary_inputs_only=True,
    cash_flow_basis='ISSUER_CONSOLIDATED_CASH_FLOW', sanity=None,
    na='Use the dated CNY statement packet, FX and issuer ADS-equivalent share bridge.',
    financial_sources=[dict(title='JD.com Q3 2026 results', period='2026-09-30',
        url='https://www.sec.gov/Archives/edgar/data/1549802/000119312526464688/d179042dex991.htm')],
    deep_dive='earnings/jd-deep-dive-2026-11-25.html',
    boot_note='JD Retail profits support investment in new businesses. The September cash bridge precedes CECONOMY consolidation.'),
'BIDU': dict(name='Baidu', yf='BIDU', cur='USD', sector='Communication Services',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    built='primary-review', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='PRIMARY_REVIEW_ONLY', primary_inputs_only=True,
    cash_flow_basis='ISSUER_CONSOLIDATED_CASH_FLOW', sanity=None,
    na='Use the dated CNY statement packet, FX and issuer ADS-equivalent share bridge.',
    financial_sources=[dict(title='Baidu Q3 2026 results', period='2026-09-30',
        url='https://ir.baidu.com/news-releases/news-release-details/baidu-announces-third-quarter-2026-results')],
    deep_dive='earnings/bidu-deep-dive-2026-11-25.html',
    boot_note='AI Cloud Infra is growing while legacy marketing contracts. Trailing consolidated free cash flow remains negative.'),
'PDD': dict(name='PDD Holdings (Pinduoduo / Temu)', yf='PDD', cur='USD',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    sector='Consumer Cyclical', built='watch', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='QUOTE_ONLY', cash_flow_basis='UNRESOLVED_ADS_RECONCILIATION',
    na='Watch only. Reconcile RMB consolidated cash flows, FX and the ADS-equivalent share denominator before valuation.',
    financial_sources=[{
        'url':'https://www.sec.gov/Archives/edgar/data/1737806/000110465926050727/pdd-20251231x20f.htm',
        'title':'PDD Holdings FY2025 Form 20-F', 'period':'FY2025'
    }],
    boot_note='Nasdaq PDD is the holding company of Pinduoduo and Temu. Each ADS represents four Class A ordinary shares.'),
'AMZN': dict(yf='AMZN', fcf=None, shares=10929.0, r=0.08, cur='USD', deliver=None, dl='', sub=None, pr=None, dil=6.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(130, 550), name='Amazon.com, Inc.',
    na='Reported TTM free cash flow to 30 Sep 2026 is -42,357m (OCF 168,300m less net capex 210,657m; Q3 2026 8-K EX-99.1, 29 Oct 2026). Negative cash flow is not used as a valuation base; nothing is estimated.',
    boot_note=('2026-12-24 owner request (Congress-flagged buy), row written by hand because the add-ticker draft found no usable '
               'Yahoo cash-flow window. Shares 10,929m = Q3 2026 diluted weighted average (8-K). Stock pay TTM 19,873m. '
               'Long-term debt 173,125m, cash 55,783m at 30 Sep 2026. dil 6.0 is the engine default, not a judgement.')),
'PRG': dict(yf='PRG', fcf=315.6, shares=39.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(12.59, 95.46), name='PROG Holdings, Inc.'),
'PSX': dict(yf='PSX', fcf=3069.0, fcf_ttm=12358.0, shares=390.07, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(63.99, 598.78), name='Phillips 66', midcycle=True, boot_note='2026-12-29 issuer check (10-K FY2025, 10-Q Q3 2026): the drafted 12,358m is a refining-margin peak, not a base. FCF after stock pay FY2023 4,577 | FY2024 2,122 | FY2025 2,509 USDm; fcf = their mean 3,069.'),
'PVH': dict(yf='PVH', fcf=715.0, shares=43.7, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(29.8, 201.5), name='PVH Corp.'),
'QNST': dict(yf='QNST', fcf=121.8, shares=57.29, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 9.5, 'v': None, 'r': 4.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.14, 45.28), name='QuinStreet, Inc.'),
'QSR': dict(yf='QSR', fcf=1580.0, shares=457.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 3.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=2.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(32.71, 163.92), name='Restaurant Brands International Inc.', share_count_override=dict(shares=457e6, asof='2026-09-30', basis='COMMON_PLUS_EXCHANGEABLE_UNITS_DILUTED'), boot_note='2026-12-29 issuer check: Yahoo counts only the 348.35m common shares, but the free cash flow is that of the whole partnership. Economic shares 457m = Q3 2026 diluted average with the exchangeable units (10-Q).'),
'R': dict(yf='R', fcf=954.0, shares=38.22, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(92.51, 614.08), name='Ryder System, Inc.'),
'RDDT': dict(yf='RDDT', fcf=1198.1, shares=193.09, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.5, 'b': 9.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(42.3, 527.0), name='Reddit, Inc.'),
'0700': dict(yf='0700.HK', fcf=None, shares=9125.0, r=0.08, cur='HKD', deliver=None, dl='', sub=None, pr=None, dil=6.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(250, 700), name='Tencent Holdings Limited',
    financial_sources=[{'title':'Tencent results announcement for the three and nine months ended 30 Sep 2026 (HKEX, 18 Nov 2026)','period':'2026-09-30'}],
    na='Reported Q3 2026 free cash flow is -RMB69.1bn (capital expenditure RMB81.4bn, incl. compute prepayments); +RMB16.9bn excluding prepayments. Negative reported cash flow is not used as a valuation base; nothing is estimated.',
    boot_note=('2026-12-24 owner request (stock with a scorecard), row written by hand because the add-ticker draft found no usable '
               'Yahoo cash-flow window. Shares 9,125m = Q3 2026 diluted weighted average (results announcement). Reports in RMB, '
               'quotes in HKD. Investment stakes (listed RMB505.4bn fair value, unlisted RMB397.2bn book) are not in any value. '
               'dil 6.0 is the engine default, not a judgement.')),
'7974': dict(yf='7974.T', fcf=None, shares=1152.92, r=0.08, cur='JPY', deliver=None, dl='', sub=None, pr=None, dil=6.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5000, 16000), name='Nintendo Co., Ltd.',
    financial_sources=[{'url':'https://www.nintendo.co.jp/ir/pdf/2026/261105e.pdf','title':'Nintendo H1 FY3/27 consolidated results (5 Nov 2026)','period':'2026-09-30'},
        {'url':'https://www.nintendo.co.jp/ir/pdf/2026/security_q2609.pdf','title':'Nintendo half-year securities report, cash flow p. 15','period':'2026-09-30'}],
    na='H1 FY3/27 operating cash flow was -JPY39.6bn (inventory build JPY283.8bn for Switch 2); TTM operating cash flow JPY112.8bn, and H1 capex is not disclosed separately. Free cash flow is therefore not established; nothing is estimated.',
    boot_note=('2026-12-24 owner request (stock with a scorecard), row written by hand because the add-ticker draft found no usable '
               'Yahoo cash-flow window. Shares 1,152.92m = period-end shares net of treasury at 30 Sep 2026. FY3/27 guide: sales '
               'JPY2,050bn, operating profit JPY370bn, net profit JPY310bn. dil 6.0 is the engine default, not a judgement.')),
'RFIL': dict(yf='RFIL', fcf=5.2, shares=11.47, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 6.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.77, 44.6), name='RF Industries, Ltd.',
    boot_note=('2026-12-22 owner decision, not tested: FCF USD5.2m is the FY2025-26 mean of OCF minus capex without working-capital swings (FY26 7.09m, FY25 3.37m; 10-K filed 21 Dec 2026), before stock pay, which the model deducts itself (FY26 1.105m). Reported FY26 OCF 9.061m minus capex 0.464m = 8.60m includes about 1.5m of receivable and inventory release; the draft TTM to Jul 2026 was 3.22m. Shares 11.47m diluted (10-K). Net cash 6.1m at 31 Oct 2026 (cash 11.566m, line of credit 5.419m); the balance draft still uses 31 Jul 2026.')),
'RIG': dict(yf='RIG', fcf=800.0, shares=2188.24, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 4.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(1.99, 15.32), name='Transocean Ltd.', midcycle=True),
'SAIC': dict(yf='SAIC', fcf=619.0, shares=41.97, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(40.54, 353.14), name='Science Applications International Corporation'),
'SBH': dict(yf='SBH', fcf=210.1, shares=91.61, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.77, 42.12), name='Sally Beauty Holdings, Inc.'),
'SFM': dict(yf='SFM', fcf=337.3, shares=92.23, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(23.19, 189.78), name='Sprouts Farmers Market, Inc.'),
'SGU': dict(yf='SGU', fcf=56.8, shares=32.8, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=8.5, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(5.86, 27.06), name='Star Group, L.P.', midcycle=True),
'SIG': dict(yf='SIG', fcf=536.5, shares=37.12, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(35.81, 258.52), name='Signet Jewelers Limited'),
'SIRI': dict(yf='SIRI', fcf=1585.0, shares=336.49, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(9.89, 68.9), name='Sirius XM Holdings Inc.'),
'SJM': dict(yf='SJM', fcf=1588.4, shares=106.95, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(44.12, 277.36), name='The J. M. Smucker Company'),
'SMP': dict(yf='SMP', fcf=146.0, shares=22.34, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(17.14, 94.54), name='Standard Motor Products, Inc.'),
'SOLV': dict(yf='SOLV', fcf=None, shares=169.96, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 1.5, 'v': None, 'r': 6.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(31.19, 188.32), name='Solventum Corporation', na='FCF non-positive (0.0m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'SPWH': dict(yf='SPWH', fcf=31.7, shares=39.23, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 4.0, 'b': 1.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=3.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(0.51, 5.71), name="Sportsman's Warehouse Holdings, Inc."),
'STGW': dict(yf='STGW', fcf=269.8, shares=247.97, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 3.0, 'v': None, 'r': 6.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.14, 24.52), name='Stagwell Inc.'),
'SU': dict(yf='SU', fcf=4955.0, fcf_ttm=8817.0, shares=1151.22, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(21.34, 160.5), name='Suncor Energy Inc.', midcycle=True, fundamentals_refresh='PRIMARY_REVIEW_ONLY', boot_note='2026-12-29 issuer check: Yahoo drafted 12,713m in CAD against a USD quote, at a peak oil price. fcf = mean of the company free funds flow less capex FY2024-25, USD 5,110m and 4,800m at 1.4418 CAD per USD, before stock pay (not broken out in the release). fcf_ttm = 12,713m CAD converted at the same rate. The annual Yahoo refresh is off because it would write CAD.'),
'SVV': dict(yf='SVV', fcf=117.3, shares=153.62, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 1.5, 'v': None, 'r': 6.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(3.45, 25.38), name='Savers Value Village, Inc.'),
'SWK': dict(yf='SWK', fcf=1718.8, shares=148.7, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(32.88, 245.36), name='Stanley Black & Decker, Inc.'),
'TDC': dict(yf='TDC', fcf=731.0, shares=91.4, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 9.5, 'b': 9.5, 'v': None, 'r': 6.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(11.93, 83.56), name='Teradata Corporation'),
'TGTX': dict(yf='TGTX', fcf=85.6, shares=151.15, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 6.0, 'b': 7.0, 'v': None, 'r': 7.5}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(13.38, 143.42), name='TG Therapeutics, Inc.'),
'THC': dict(yf='THC', fcf=3328.0, shares=79.59, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 7.5, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(78.79, 630.86), name='Tenet Healthcare Corporation'),
'TNET': dict(yf='TNET', fcf=286.0, shares=45.81, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(16.81, 153.18), name='TriNet Group, Inc.'),
'TNL': dict(yf='TNL', fcf=417.0, shares=60.25, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(30.49, 172.64), name='Travel + Leisure Co.'),
'TPC': dict(yf='TPC', fcf=672.5, shares=52.61, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(33.38, 208.62), name='Tutor Perini Corporation'),
'TSM': dict(yf='TSM', fcf=1457584.3, shares=5186.47, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.5, 'c': 9.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(149.26, 974.94), name='Taiwan Semiconductor Manufacturing Company Limited'),
'TTMI': dict(yf='TTMI', fcf=14.8, shares=105.38, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 4.0, 'b': 7.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(26.33, 447.66), name='TTM Technologies, Inc.'),
'UNFI': dict(yf='UNFI', fcf=323.0, shares=60.05, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': 3.0, 'v': None, 'r': 4.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(16.03, 115.52), name='United Natural Foods, Inc.'),
'UPBD': dict(yf='UPBD', fcf=433.6, shares=58.3, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(7.49, 68.1), name='Upbound Group, Inc.'),
'UPS': dict(yf='UPS', fcf=6351.0, shares=851.47, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(45.78, 244.82), name='United Parcel Service, Inc.'),
'UPST': dict(name='Upstart Holdings', yf='UPST', cur='USD',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    sector='Platform', built='watch', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='QUOTE_ONLY', cash_flow_basis='LENDER_CASH_FLOW_NOT_FCF',
    na='Watch only (user request, 1 Dec 2026). A lending platform: operating cash flow is driven by loan purchases '
       'and sales (9M 2026: -$290m), so the FCF model does not apply; with the bank charter (OCC conditional approval, '
       'FDIC and Fed pending) it becomes a bank, which the model leaves out. Needs a lender method before any score.',
    financial_sources=[{
        'url': 'https://www.sec.gov/Archives/edgar/data/1647639/000164763926000084/upst-20260930.htm',
        'title': 'Upstart Holdings Form 10-Q, quarter ended 30 Sep 2026', 'period': '2026-09-30'}],
    deep_dive='earnings/upst-deep-dive-2026-12-01.html',
    boot_note='AI lending marketplace. Q3 2026 revenue $370.5m (+34%), net income $36.6m; FY2026 guidance cut to '
              '$1.35bn revenue and $260m adjusted EBITDA. Convertible notes $1.62bn; equity $887m.'),
'ARCC': dict(name='Ares Capital', yf='ARCC', cur='USD',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    sector='Platform', built='watch', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='QUOTE_ONLY', cash_flow_basis='LENDER_CASH_FLOW_NOT_FCF',
    na='Watch only (user request, 31 Dec 2026). A business development company: it borrows to lend, so operating cash flow '
       'moves with new loans and repayments and the FCF model does not apply. Its yardsticks are core earnings against '
       'the dividend, net asset value and non-accrual loans. The regime table maps no financials, so it is filed under Platform '
       'like UPST; no score uses that. Needs a lender method before any score.',
    financial_sources=[{
        'url': 'https://www.sec.gov/Archives/edgar/data/1287750/000162828026067383/arcc-20260930.htm',
        'title': 'Ares Capital Form 10-Q, quarter ended 30 Sep 2026', 'period': '2026-09-30'}],
    boot_note='Largest listed US private-credit lender by market value. Q3 2026 core EPS $0.46 against a $0.48 dividend; net '
              'asset value $19.31 a share; non-accruals 1.4% of fair value; debt/equity 1.11x. Agreed on 26 Oct 2026 to buy '
              'MidCap Financial Investment Corporation (MFIC) for cash and stock.'),
'PTON': dict(yf='PTON', fcf=453.7, shares=445.85, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 7.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=2.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(1.83, 14.04), name='Peloton Interactive, Inc.'),
'PYPL': dict(yf='PYPL', fcf=6299.0, shares=830.66, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 8.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(19.23, 127.86), name='PayPal Holdings, Inc.'),
'REGN': dict(yf='REGN', fcf=3628.1, shares=103.45, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(295.76, 1985.14), name='Regeneron Pharmaceuticals, Inc.'),
'RHM': dict(yf='RHM.DE', fcf=496.0, shares=46.67, r=0.08, cur='EUR', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 4.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(346.15, 3932.0), name='Rheinmetall AG'),
'RKLB': dict(yf='RKLB', fcf=None, shares=672.97, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 1.5, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(19.99, 302.0), name='Rocket Lab Corporation', na='FCF non-positive (-325.6m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'ROK': dict(yf='ROK', fcf=1701.0, shares=109.76, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(173.76, 994.72), name='Rockwell Automation, Inc.'),
'SNAP': dict(yf='SNAP', fcf=776.6, shares=1726.58, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 6.0, 'b': 1.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(1.9, 18.14), name='Snap Inc.'),
'SSD': dict(yf='SSD', fcf=495.8, shares=40.54, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CLOCK', ins='NOT CHECKED', held=False, sector='Materials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(78.16, 426.98), name='Simpson Manufacturing Co., Inc.', midcycle=False,
    midcycle_note='Building-products manufacturer (connectors, anchors), not a commodity producer: its prices are not a commodity price. Valued on current cash flow like CAT, ENS and ROK; the four-year mean was held down by 2024 plant capex (FCF 158m against 298-338m in the other years).'),
'PTC': dict(yf='PTC', fcf=935.5, shares=108.63, r=0.08, cur='USD', deliver=19.2, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': 7.0, 'p': 9.0, 'c': None, 'b': None, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['FY', '2025-09-30'], 'rev_prev': ['FY', '2024-09-30'], 'opinc': ['FY', '2025-09-30'], 'ebitda': None, 'netdebt': '2026-06-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(54.25, 393.58), name='PTC Inc.'),
'CPAY': dict(yf='CPAY', fcf=1333.2, shares=63.97, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.0, 'b': 4.5, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(135.61, 959.06), name='Corpay, Inc.'),
'SSNC': dict(yf='SSNC', fcf=1555.7, shares=234.82, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.0, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(30.7, 179.86), name='SS&C Technologies Holdings, Inc.'),
'RMD': dict(yf='RMD', fcf=1588.4, shares=140.66, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.0, 'b': 9.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(90.14, 555.34), name='ResMed Inc.'),
'SMCI': dict(yf='SMCI', fcf=None, shares=656.97, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 1.5, 'b': 8.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(9.74, 102.8), na='FCF non-positive (-6,971.9m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'SZU': dict(yf='SZU.DE', fcf=235.0, shares=204.18, r=0.08, cur='EUR', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 4.0, 'b': None, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'rev': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'opinc': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'ebitda': ['TTM', '2026-08-31', '2026-05-31', '2026-02-28', '2025-11-30'], 'netdebt': '2026-08-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Defensive', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(4.46, 27.14), name='Südzucker AG'),
'TEAM': dict(name='Atlassian', yf='TEAM', fcf=1667.0, shares=253.14, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 9.0, 'b': 8.0, 'v': None, 'r': 7.5}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(28.0, 459.92)),
'TPR': dict(name='Tapestry', yf='TPR', fcf=1880.5, shares=196.52, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': None, 'c': 9.0, 'b': 7.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': None, 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(49.51, 329.6)),
'TTWO': dict(name='Take-Two Interactive', yf='TTWO', fcf=337.5, shares=186.98, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 2.0, 'c': 6.0, 'b': 7.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(91.93, 531.88)),
'SNDK': dict(name='Sandisk', yf='SNDK', cur='USD',
    fcf=None, shares=None, r=.090, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='SELLING', held=False,
    sector='Technology', built='watch', midcycle=True, normalization_status='REVIEW_REQUIRED',
    sanity=(20, 600),
    share_split=dict(ratio=8, effective='2026-11-20',
        source='https://www.sec.gov/Archives/edgar/data/2023554/000162828026075127/sndk-20261119.htm'),
    financial_sources=[{
        'url':'https://www.sec.gov/Archives/edgar/data/2023554/000162828026068601/sndk-20261002.htm',
        'title':'Sandisk 10-Q, quarter ended 2 Oct 2026 (Q1 FY2027)', 'period':'2026-10-02'
    }],
    boot_note=('2026-11-27 review: Q1 FY27 (to 2 Oct 2026, 10-Q) revenue $11,031m vs $2,308m a year earlier, gross '
        'margin 85%, net income $8,101m, operating cash $6,363m, capex $54m: a NAND price peak, so the row is scored '
        'on mid-cycle (mean annual) cash flow, not the peak quarter. 8-for-1 split in November 2026. Insiders '
        '(Form 4, May-Nov 2026): no open-market purchases; $134.6m of sales, incl. CEO Goeckeler $105.0m in Sep 2026 '
        'at about $1,523-1,576 before the split (~$190-197 after), CTO Ilkbahar $11.6m, CLO Shek $9.7m (monthly), '
        'CAO Pokorny $5.9m (26,016 shares at $90.99 on 23 Nov), CFO Visoso $1.6m.')),
'V': dict(yf='V', fcf=22057.0, shares=1867.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, pr=None, dil=6.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(146.95, 897.26), name='Visa Inc.', boot_note='2026-12-29 hand row from the 10-K FY2026 (Sep) (owner request; the add-ticker batch could not include it). FCF TTM USD 22,057.0m = operating cash flow 23,728.0 - capex 1,671.0, before stock pay of 928.0, which the valuation deducts. Payment network, not a lender: sector as CPAY/PYPL. Shares: 1,867m, all classes as converted to class A at 30 Sep 2026. Debt 22,071 vs cash 12,938. dil 6.0 is the engine default. sub left empty: qualitative scores not reviewed. Insider activity not checked.'),
'VEEV': dict(yf='VEEV', fcf=1665.5, shares=163.77, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.5, 'b': 9.5, 'v': None, 'r': 4.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(74.03, 651.98), name='Veeva Systems Inc.'),
'VG': dict(yf='VG', fcf=None, shares=2517.65, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 1.5, 'b': 3.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=3.5, clock='DIV', ins='NOT CHECKED', held=False, sector='Energy', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.86, 35.24), name='Venture Global, Inc.', midcycle=True, na='FCF non-positive (-7,513.0m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'VIS': dict(name='Viscofan', yf='VIS.MC', cur='EUR',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    sector='Consumer Defensive', built='watch', normalization_status='REVIEW_REQUIRED',
    sanity=(25, 110), fundamentals_refresh='PRIMARY_REVIEW_ONLY', primary_inputs_only=True,
    cash_flow_basis='ISSUER_CONSOLIDATED_CASH_FLOW',
    na='Use the dated consolidated FY cash-flow statement and net outstanding share count. September earnings have no matching nine-month cash-flow statement.',
    financial_sources=[{
        'url':'https://public.viscofan.com/investor-relations/financialinformation/en/Informe%20consolidado%20Grupo%20Viscofan%202025_EN_v2.pdf',
        'title':'Viscofan audited consolidated financial statements FY2025', 'period':'2025-12-31'
    }, {
        'url':'https://public.viscofan.com/investor-relations/financialinformation/en/Presentaci%C3%B3n%20Resultados%202025%20y%20BEAT30_EN.pdf',
        'title':'Viscofan 2025 results and Beat\'30 strategy presentation', 'period':'2025-12-31'
    }, {
        'url':'https://public.viscofan.com/investor-relations/financialinformation/en/Nota%20de%20resultados.%20Enero-Septiembre%202026_EN.pdf',
        'title':'Viscofan results report January-September 2026', 'period':'2026-09-30'
    }],
    boot_note='2026-11-25 review: 9M26 revenue EUR965.4m (+3.1%), EBITDA EUR207.7m (-4.9%), net profit EUR111.8m (+2.9%); 2026 EBITDA guidance cut to EUR290-295m; net bank debt EUR266.6m after EUR99.7m of buybacks. See earnings/viscofan-deep-dive-2026-11-25.html.'),
'VNT': dict(name='Vontier Corporation', yf='VNT', cur='USD',
    fcf=None, shares=None, deliver=None, deliver_basis='UNSPECIFIED', dl='',
    sub=None, pr=None, dil=None, clock=None, ins='NOT CHECKED', held=False,
    sector='Industrials', built='watch', normalization_status='REVIEW_REQUIRED',
    fundamentals_refresh='PRIMARY_REVIEW_ONLY', cash_flow_basis='PENDING_CONTINUING_BUSINESS_REVIEW',
    na='Valuation watch. Reconcile continuing-business FCF after the June 30 sale of Teletrac Navman, including customer financing and restructuring cash costs.',
    financial_sources=[{
        'url':'https://www.sec.gov/Archives/edgar/data/1786842/000162828026070789/vnt-20261002.htm',
        'title':'VNT Q3 2026 Form 10-Q', 'period':'2026-10-02'
    }],
    boot_note='2026-11-22 review: reported trailing FCF was USD 416.5m, including periods before the disposal. The quarter ending October 2 generated USD 122.0m before management adjustments.'),
'VOW3': dict(yf='VOW3.DE', fcf=None, shares=501.3, r=0.08, cur='EUR', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 1.5, 'b': 4.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(32.96, 218.3), name='Volkswagen AG', na='FCF non-positive (-7,489.0m from Yahoo); NGV intentionally disabled until a model-appropriate metric is supplied'),
'VRTX': dict(yf='VRTX', fcf=3202.3, shares=253.54, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 9.0, 'c': 9.0, 'b': 8.0, 'v': None, 'r': 4.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(206.13, 1143.5), name='Vertex Pharmaceuticals Incorporated'),
'VSTS': dict(yf='VSTS', fcf=136.4, shares=132.17, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 1.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Industrials', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(3.02, 34.72), name='Vestis Corporation'),
'VSXY': dict(yf='VSXY', fcf=554.0, shares=79.87, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 4.5, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(21.0, 232.64), name='Victoria’s Secret & Co.'),
'WAT': dict(yf='WAT', fcf=290.6, shares=98.29, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 4.0, 'c': 6.0, 'b': 3.0, 'v': None, 'r': 1.0}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=0.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(141.38, 984.34), name='Waters Corporation'),
'WDAY': dict(yf='WDAY', fcf=2844.0, shares=238.0, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 9.0, 'b': 7.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(55.18, 454.98), name='Workday, Inc.'),
'WEN': dict(yf='WEN', fcf=221.6, shares=191.24, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 1.5, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(2.97, 19.78), name="The Wendy's Company"),
'WMG': dict(yf='WMG', fcf=201.0, shares=526.02, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 4.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=5.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Communication Services', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(11.67, 70.84), name='Warner Music Group Corp.'),
'WWW': dict(yf='WWW', fcf=211.5, shares=82.09, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=7.0, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(7.0, 53.9), name='Wolverine World Wide, Inc.'),
'YETI': dict(name='YETI Holdings', yf='YETI', fcf=192.9, shares=72.99, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 6.0, 'b': 8.0, 'v': None, 'r': 9.0}, draft_periods={'fcf': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'rev': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'opinc': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'ebitda': ['TTM', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'], 'netdebt': '2026-06-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Consumer Cyclical', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(17.45, 107.98)),
'ZBH': dict(yf='ZBH', fcf=1507.3, shares=189.25, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 6.0, 'c': 7.5, 'b': 6.0, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'rev': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'opinc': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'ebitda': ['TTM', '2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31'], 'netdebt': '2026-09-30'}, pr=None, dil=9.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Healthcare', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(39.56, 225.1), name='Zimmer Biomet Holdings, Inc.'),
'ZM': dict(yf='ZM', fcf=1925.1, shares=289.59, r=0.08, cur='USD', deliver=None, deliver_basis='REVENUE_PROXY', dl='revenue growth (PROXY)', sub=None, draft_components={'g': None, 'p': 7.5, 'c': 9.5, 'b': None, 'v': None, 'r': None}, draft_periods={'fcf': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'rev': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'opinc': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'ebitda': ['TTM', '2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31'], 'netdebt': '2026-07-31'}, pr=None, dil=8.5, clock='CONC', ins='NOT CHECKED', held=False, sector='Technology', built='auto', normalization_status='REVIEW_REQUIRED', sanity=(35.35, 229.48), name='Zoom Communications, Inc.'),
}

# ---------------- engine ----------------
def ngv(d):
    """[CHANGE] r is now COMPUTED where possible, not assigned.

       The hand-set rates (0.075 to 0.105) were judgements doing enormous
       unexamined work. Worked from the FMP Advanced DCF for JNJ and AAPL at
       the same FCF per share: under a flat 8% the two read 65% and 52% cover,
       nearly identical. Under their real WACCs -- 5.36% and 8.67% -- they are
       49 cover-points apart. A beta-0.39 pharma and a beta-1.09 consumer-tech
       company cannot share a discount rate.

       r_wacc is filled during the price fetch. A row whose beta fetch fails
       keeps its hand-set r, so nothing breaks."""
    if isinstance(d.get('dynamic_analysis'), dict):
        return d['dynamic_analysis'].get('valuation', {}).get('ngv_per_share')
    f, s = d.get('fcf'), d.get('shares')
    r = d.get('r_wacc') or d.get('r', .08)
    return None if (f is None or s is None or not r) else (f/s)/r

def rate_used(d):
    """Which discount rate this row is actually valued on, and where it came from."""
    if isinstance(d.get('dynamic_analysis'), dict):
        rate = d['dynamic_analysis'].get('parameters', {}).get('discount_rate_pct')
        if positive_number(rate):
            return rate / 100., 'cost-of-equity'
    if d.get('primary_perimeter_since'):
        return None, 'unavailable'
    return (d['r_wacc'], 'wacc') if d.get('r_wacc') else (d.get('r', .08), 'manual')

def cover(d):
    n, p = ngv(d), d.get('price')
    return None if (n is None or not p) else n/p

def implied_growth(d):
    c = cover(d)
    r = rate_used(d)[0]   # must match ngv(), or cushion lies
    return None if c is None or r is None else r*(1-c)/(1+c*r)

def cushion(d):
    """Compare cash-flow growth only; untyped and proxy metrics stay descriptive.

    A revenue, bookings, earnings or production growth rate cannot be subtracted
    from reverse-DCF cash-flow growth. Retain the mid-cycle producer exclusion.
    """
    if not EVIDENCE.growth_contract(d)['comparable']: return None
    g, dv = implied_growth(d), d.get('deliver')
    return None if (g is None or dv is None) else dv - 100*g

CUSHION_TOL = 0.5     # percentage points

def cushion_neg(d):
    """[FIX] A cushion of -0.2 is arithmetic noise, not evidence that the price
       demands more than the business delivers. It fired DO NOT ADD on LVMH for
       weeks while I called it a rounding artefact in prose and left the code
       alone. Anything inside +/-0.5pp now counts as flat."""
    cu = cushion(d)
    return cu is not None and cu < -CUSHION_TOL

def entry_price(d, target=.60):
    if d.get("cash_offer"):
        return None
    n = ngv(d);  return None if n is None else n/target

def entry_gap(d, target=.60):
    if d.get("cash_offer"):
        return None
    c = cover(d);  return None if c is None else c/target - 1

def epv(d):
    """EPV per share, populated by populate_epv(). Separate from NGV by design."""
    if _epv_input_block(d):
        return None
    return d.get('epv_value')


def _epv_input_block(d):
    if d.get('yf') == 'CRWV':
        return 'EPV unavailable until CoreWeave replacement capex and financing are normalized.'
    if d.get('primary_perimeter_since'):
        return 'EPV unavailable until its annual inputs have been reconciled to the separated business.'
    if d.get('fundamentals_refresh') == 'QUOTE_ONLY':
        return 'EPV unavailable for a quote-only watch entry.'
    analysis = d.get('dynamic_analysis') or {}
    if analysis.get('valuation_input_conflicts'):
        return 'EPV blocked: unresolved monetary input conflicts.'
    bridge = analysis.get('common_equity_basis') or {}
    if bridge.get('enterprise_epv_compatible') is False:
        return 'EPV blocked: annual enterprise inputs need a matching scope and senior-capital bridge.'
    return None


def epv_cover(d):
    """EPV / price. Diagnostic only; never enters score(), risk() or regime fit."""
    e, p = epv(d), d.get('price')
    return None if (e is None or not p) else e / p


def valuation_gap(d):
    """EPV relative to NGV. -0.49 means EPV is 49% below NGV."""
    n, e = ngv(d), epv(d)
    if n is None or e is None or n <= 0:
        return None
    return e / n - 1.0


def valuation_read(d):
    """Describe agreement/divergence without manufacturing a composite valuation score."""
    n, e = ngv(d), epv(d)
    if n is None and e is None: return 'NO VALUE'
    if n is None: return 'EPV ONLY'
    if e is None: return 'NGV ONLY'
    if n <= 0 or e <= 0: return 'CHECK'
    g = abs(e / n - 1.0)
    if g <= .15: return 'AGREE'
    if g <= .35: return 'DIVERGE'
    return 'WIDE GAP'

def valuation_gap_class(d):
    g = valuation_gap(d)
    if g is None: return 'pr na'
    a = abs(g)
    return 'pr pos' if a <= .15 else ('pr mid' if a <= .35 else 'pr neg')


def priced_in_live(d):
    """[FIX] cover is live, pr was static. When the price moved, cover updated
       and the SCORE DID NOT -- the stale-cover bug one level up. Derive pr from
       cover on every run; fall back to the stored value when there is no price.
       Same mapping used by autoscore, including the Pfizer rule: a negative
       cushion costs 2.0 points however good the cover looks."""
    c = cover(d)
    if c is None: return d.get('pr')
    pct = c * 100
    for hi, v in ((15,1.5),(25,2.5),(35,3.0),(45,4.5),(60,5.5),(75,7.0),(90,8.0),(100,9.0),(1e9,9.5)):
        if pct < hi: pr = v; break
    if cushion_neg(d): pr = max(1.0, pr - 2.0)
    return round(pr, 1)

def score(d):
    """[FIX] 28 of 48 rows had sub=None, so score() returned None, so risk()
       returned None, so verdict() said NO SCORE -- four blank columns per row.
       Those rows DO have a published total from the master sheet; only the
       category splits are missing. Fall back to it and flag the provenance."""
    if isinstance(d.get('dynamic_analysis'), dict):
        return d['dynamic_analysis'].get('model_score')
    sub = d.get('sub')
    if not sub or len(sub) != 6: return d.get('score_fixed')
    g,p,c,b,v,r = sub
    core = g*W['g']+p*W['p']+c*W['c']+b*W['b']+v*W['v']+r*W['r']
    dil = d.get('dil', 6.0)
    pr = priced_in_live(d)                     # live, not the stored constant
    return (core + dil*W['d'])/(1-W['pr']) if pr is None else core + pr*W['pr'] + dil*W['d']


def score_components(d):
    """Explain the existing arithmetic without changing score() or its inputs."""
    if isinstance(d.get('dynamic_analysis'), dict):
        return d['dynamic_analysis']['score_explanation']
    total = score(d)
    result = dict(schema='score-explanation-v1', total=total, components=[],
                  denominator=None, sum_contributions=None, reconciles=None,
                  status='UNAVAILABLE' if total is None else 'PUBLISHED_TOTAL')
    sub = d.get('sub')
    if not sub or len(sub) != 6:
        return result
    values = dict(zip(('g', 'p', 'c', 'b', 'v', 'r'), sub))
    values.update(pr=priced_in_live(d), d=d.get('dil', 6.0))
    labels = dict(g='Growth', p='Profitability', c='Cash Generation', b='Balance Sheet',
                  v='Valuation', pr='Priced-In Expectations', r='Shareholder Returns', d='Dilution')
    denominator = 1 - W['pr'] if values['pr'] is None else 1.0
    for key, weight in W.items():
        value = values[key]
        effective = 0.0 if value is None else weight / denominator
        source = 'Stored category assessment'
        if key == 'pr':
            source = ('Live Cover mapping; cash-flow cushion penalty if applicable'
                      if cover(d) is not None else 'Stored fallback; no usable Cover')
        elif key == 'd':
            source = 'Stored dilution assessment' if 'dil' in d else 'Legacy neutral default: 6'
        result['components'].append(dict(key=key, label=labels[key], value=value,
                                         nominal_weight=weight, effective_weight=effective,
                                         contribution=value * effective if value is not None else 0.0,
                                         source=source))
    contributions = sum(c['contribution'] for c in result['components'])
    result.update(status='DECOMPOSED', denominator=denominator,
                  sum_contributions=contributions,
                  reconciles=math.isclose(contributions, total, rel_tol=0, abs_tol=1e-12))
    return result

def risk(d):
    s = score(d)
    if s is None: return None
    sub = d.get('sub'); dil = d.get('dil', 6.0)
    bs = sub[3] if (sub and len(sub)==6) else 6.0
    x = 3.0 - .40*(bs-6)/2 - .40*(dil-6)/2
    if priced_in_live(d) is None: x += 1.0
    if cushion_neg(d): x += .6
    if s < 3.50: x += .5
    return max(1.0, min(5.0, round(max(x, d.get('risk_floor', 0)), 1)))

def band(s):
    if s is None: return ('NO SCORE','empty')
    for lim,name,css in BANDS:
        if s < lim: return (name,css)
    return ('STRONG BUY','p-sbuy')

def legacy_verdict(t, d):
    if positive_number(d.get('price')) is None:
        return ('NO QUOTE', 'v-hold')
    s, rk = score(d), risk(d)
    if s is None: return ('NO SCORE','v-hold')
    if d.get('trap'): return ('TRAP BUY','v-trap')
    if cushion_neg(d):
        return ('DO NOT ADD','v-avoid') if s < 7.00 else ('BUY &middot; CUSHION NEG','v-avoid')
    if s >= 7.00:
        return ('BUY &middot; LOW RISK','v-buy') if rk <= 2.4 else \
               (('BUY &middot; MOD','v-buymod') if rk <= 3.2 else ('BUY &middot; HIGH RISK','v-buyhi'))
    if s >= 5.50:
        return ('ACCUMULATE','v-acc') if rk <= 2.4 else ('HOLD','v-hold')
    return ('AVOID','v-avoid') if s >= 3.50 else ('SELL','v-sell')


def assessment(d, *, ticker=None, reviews=None, as_of=None, notes=None):
    """Strict model arithmetic and approval; score() remains legacy replay only."""
    pr = priced_in_live(d) if positive_number(d.get('price')) and cover(d) is not None else None
    if notes is None:
        notes = json.loads(Path(__file__).with_name('scanner_notes.json').read_text(encoding='utf-8'))
    row = dict(d, review_objections=d.get('review_objections',
               notes.get('entries', {}).get(ticker, {}).get('objections', [])))
    return ASSESSMENT.assess(row, W, priced_in=pr, raw_score=score(d),
                             ticker=ticker, reviews=reviews, as_of=as_of)


def verdict(t, d, *, assessed=None):
    if positive_number(d.get('price')) is None:
        return ('NO QUOTE', 'v-hold')
    assessed = assessment(d, ticker=t) if assessed is None else assessed
    if assessed['rating'] is None:
        return ('REVIEW REQUIRED', 'v-hold')
    return legacy_verdict(t, d)


# =====================================================================
# MACRO REGIME FIT
# Five regimes on the growth x inflation grid. Scored 0-100 per ticker,
# mechanically, from four inputs -- not from a feel for the sector.
#
# The key idea: COVER IS DURATION. A row with 25% cover holds three
# quarters of its value in far-future cash flows, so a rising discount
# rate destroys it. A row with 98% cover is short-duration -- its value
# is cash already produced. That is why NVDA and WKL sit at opposite
# ends of the stagflation column despite both being "good businesses".
# =====================================================================
REGIMES = ['GOLDILOCKS', 'REFLATION', 'INFLATION', 'STAGFLATION', 'RECESSION']
REGIME_CSS = {'GOLDILOCKS':'g-gold','REFLATION':'g-refl','INFLATION':'g-infl',
              'STAGFLATION':'g-stag','RECESSION':'g-rec'}

# sector affinity, -2 to +2
AFF = {
'GOLDILOCKS': {'Real Estate':0,'Consumer Cyclical':2,'Communication Services':1,'Technology':2,'Consumer Defensive':-1,'Healthcare':0,'Semis':2,'Software':2,'AI Infra':2,'Ad Tech':2,'AdTech':2,'Platform':2,'Space':2,
    'MedTech':1,'Luxury':1,'Apparel':1,'Info Svcs':1,'Health Data':1,'Biotech':1,
    'Services':0,'Industrials':0,'Automotive':1,'Media':0,'Restaurant':0,'Animal Health':0,'Aerospace':0,
    'Staples':-1,'Utilities':-1,'REIT':-1,'Health Ins':-1,'Pharma':-1,
    'Energy':-2,'Midstream':-2,'Materials':-2},
'REFLATION': {'Real Estate':-1,'Consumer Cyclical':1,'Communication Services':1,'Technology':1,'Consumer Defensive':-1,'Healthcare':-1,'Energy':2,'Materials':2,'Aerospace':2,'Midstream':2,
    'Semis':1,'Luxury':1,'Apparel':1,'Platform':1,'Media':1,'Restaurant':1,
    'Software':0,'Industrials':2,'Automotive':2,'Info Svcs':0,'Services':0,'MedTech':0,'Space':0,'Health Data':0,'Ad Tech':0,'AdTech':0,'Animal Health':0,
    'Staples':-1,'Utilities':-1,'Pharma':-1,'Health Ins':-1,'REIT':-2,'Biotech':-2,'AI Infra':0},
'INFLATION': {'Real Estate':2,'Consumer Cyclical':-1,'Communication Services':-1,'Technology':-1,'Consumer Defensive':1,'Healthcare':0,'Energy':2,'Midstream':2,'Materials':2,'REIT':2,'Utilities':2,
    'Staples':1,'Restaurant':1,'Info Svcs':1,'Luxury':1,
    'MedTech':0,'Industrials':1,'Automotive':-1,'Pharma':0,'Services':0,'Health Ins':0,'Aerospace':0,'Animal Health':0,
    'Software':-1,'Platform':-1,'Apparel':-1,'Media':-1,
    'Semis':-2,'AI Infra':-2,'Space':-2,'Biotech':-2,'Ad Tech':-2,'AdTech':-2,'Health Data':-2},
'STAGFLATION': {'Real Estate':1,'Consumer Cyclical':-1,'Communication Services':-1,'Technology':-2,'Consumer Defensive':1,'Healthcare':0,'Energy':2,'Midstream':2,'Materials':2,
    'Utilities':1,'REIT':1,'Staples':1,'Info Svcs':1,
    'Pharma':0,'Industrials':-1,'Automotive':-2,'MedTech':0,'Health Ins':0,'Restaurant':0,'Services':0,'Animal Health':0,
    'Luxury':-1,'Apparel':-1,'Media':-1,'Platform':-1,'Aerospace':-1,
    'Semis':-2,'Software':-2,'AI Infra':-2,'Space':-2,'Biotech':-2,'Ad Tech':-2,'AdTech':-2,'Health Data':-2},
'RECESSION': {'Real Estate':1,'Consumer Cyclical':-1,'Communication Services':0,'Technology':0,'Consumer Defensive':2,'Healthcare':2,'Staples':2,'Pharma':2,'Utilities':2,'Health Ins':2,
    'MedTech':1,'Info Svcs':1,'Services':1,'Animal Health':1,'REIT':1,
    'Software':0,'Industrials':-1,'Automotive':-2,'Media':0,'Restaurant':0,'Midstream':0,
    'Luxury':-1,'Apparel':-1,'Platform':-1,'Semis':-1,'Materials':-1,'Aerospace':-1,'Energy':-1,
    'AI Infra':-2,'Space':-2,'Biotech':-2,'Ad Tech':-2,'AdTech':-2,'Health Data':-2},
}
# how hard duration, balance sheet and payout bite in each regime
DUR_W = {'GOLDILOCKS':-0.35,'REFLATION':0.00,'INFLATION':0.45,'STAGFLATION':0.55,'RECESSION':0.45}
BS_W  = {'GOLDILOCKS':0.5,'REFLATION':0.5,'INFLATION':1.5,'STAGFLATION':2.5,'RECESSION':3.0}
PAY_W = {'GOLDILOCKS':0.5,'REFLATION':0.5,'INFLATION':1.5,'STAGFLATION':1.5,'RECESSION':1.5}

REGIME_MODEL_VERSION = 'v15.1-golden-2026-09-13'
REGIME_SECTOR_MULT = 12.0
REGIME_DURATION_CLAMP = 40.0
REGIME_SPEC_EXPECTED_SHA256 = '78c4c1681fe507136a77e06e02f5ffcadcc86a165a3376366744a815c6b1121d'


def regime_spec_sha256():
    payload = dict(AFF=AFF, DUR_W=DUR_W, BS_W=BS_W, PAY_W=PAY_W,
                   sector_mult=REGIME_SECTOR_MULT, duration_clamp=REGIME_DURATION_CLAMP)
    raw = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


def regime_fit_components(d):
    """Return the exact live regime formula as auditable components.

    This is deliberately boring: the coefficients below are the pre-v2 model.
    Changing one is a MODEL CHANGE and must update the golden-master fixtures.
    Portfolio weight, score, risk, momentum and valuation never enter this function.
    """
    c = cover(d)
    if c is None: return {}
    sec = d.get('sector','')
    sub = d.get('sub')
    bs  = sub[3] if (sub and len(sub)==6) else 6.0
    pay = sub[5] if (sub and len(sub)==6) else 6.0
    dur = max(-REGIME_DURATION_CLAMP, min(REGIME_DURATION_CLAMP, (c - 0.60) * 100))
    out = {}
    for r in REGIMES:
        base = 50.0
        sector = REGIME_SECTOR_MULT * AFF[r].get(sec, 0)
        duration = DUR_W[r] * dur
        balance = BS_W[r] * (bs - 6)
        payout = PAY_W[r] * (pay - 6)
        raw = base + sector + duration + balance + payout
        out[r] = dict(base=base, sector=sector, duration=duration,
                      balance=balance, payout=payout, duration_input=dur,
                      raw=raw, total=round(max(0.0, min(100.0, raw)), 1))
    return out


def regime_scores(d):
    """0-100 per regime, preserving the v15.1 formula exactly."""
    comp = regime_fit_components(d)
    return {r: comp[r]['total'] for r in REGIMES} if comp else {}


def opportunity(d, *, regime, as_of=None, weights=None):
    """Current automatic signal; legacy scores and analyst approvals stay separate.

    `weights` (macro regime_weights) spreads the macro fit over the regimes the
    reading could be in; without it the single current regime is scored."""
    spec = dict(affinity=AFF,duration=DUR_W,balance=BS_W,payout=PAY_W,
                multiplier=REGIME_SECTOR_MULT,clamp=REGIME_DURATION_CLAMP,
                version=REGIME_MODEL_VERSION)
    result = OPPORTUNITY.assess(d, regime=regime, as_of=as_of, spec=spec, weights=weights)
    if d.get('midcycle') and result.get('label'):
        result['cash_flow_sensitivity'] = OPPORTUNITY.cash_flow_sensitivity(
            d, regime=regime, spec=spec, as_of=as_of, weights=weights)
    result['price_thresholds'] = (None if result.get('withdrawn') else
        OPPORTUNITY.price_thresholds(d, regime=regime, spec=spec, as_of=as_of, weights=weights))
    if d.get('cash_scenario') and not result.get('withdrawn'):
        scenario = OPPORTUNITY.cash_scenario(d, regime=regime, spec=spec, as_of=as_of, weights=weights)
        if scenario:
            result['cash_scenario'] = scenario
    # Rule G1: a Buy in a falling weekly trend waits (rank and new entries), label unchanged.
    trend_gate = SIGNAL_CHECKS.gate(result.get('label'), d.get('trend_40w'))
    if trend_gate:
        result['trend_gate'] = trend_gate
    return result


def cycle_comparison(ticker, row, official, packets, *, regime, weights=None):
    """Attach the pilot to display packets only. Ranking still uses v18.1."""
    if ticker not in packets and not row.get('midcycle'):
        return official
    spec = dict(affinity=AFF,duration=DUR_W,balance=BS_W,payout=PAY_W,
                multiplier=REGIME_SECTOR_MULT,clamp=REGIME_DURATION_CLAMP,
                version=REGIME_MODEL_VERSION)
    as_of = ASSESSMENT.timestamp(official['as_of'])

    def recalculate(pe):
        changed = copy.deepcopy(row)
        changed['dynamic_analysis']['metrics']['valuation_pe'] = pe
        return OPPORTUNITY.assess(changed,regime=regime,spec=spec,as_of=as_of,weights=weights)

    shadow = CYCLE_SHADOW.compare(packets.get(ticker),official,row,cutoff=as_of.date(),
                                  recalculate=recalculate)
    return dict(official,cycle_shadow=shadow)


def current_comparison(ticker, row, official, reviews, *, regime, weights=None):
    """Attach the issuer-checked current-window comparison (research only); the official result is unchanged."""
    entry = ((reviews or {}).get('entries') or {}).get(ticker)
    if not CURRENT_SHADOW.section(entry) or not official or not official.get('as_of'):
        return official
    spec = dict(affinity=AFF,duration=DUR_W,balance=BS_W,payout=PAY_W,
                multiplier=REGIME_SECTOR_MULT,clamp=REGIME_DURATION_CLAMP,
                version=REGIME_MODEL_VERSION)
    as_of = ASSESSMENT.timestamp(official['as_of'])
    return CURRENT_SHADOW.compare(official, row, entry,
        assess=lambda r: OPPORTUNITY.assess(r,regime=regime,spec=spec,as_of=as_of,weights=weights),
        thresholds=lambda r: OPPORTUNITY.price_thresholds(r,regime=regime,spec=spec,as_of=as_of,weights=weights))


# Frozen fixtures catch coefficient/clamp drift. These examples intentionally include
# the three names that exposed the v2 regression plus explicit clamp boundaries.
REGIME_GOLDEN = (
    ('NVDA', 'Semis', 0.21714285714285714, 9.0, 6.0,
     {'GOLDILOCKS':88.9,'REFLATION':63.5,'INFLATION':13.3,'STAGFLATION':12.4,'RECESSION':29.8}),
    ('ROAD', 'Industrials', 0.21636363636363637, 4.5, 1.5,
     {'GOLDILOCKS':60.4,'REFLATION':71.0,'INFLATION':35.7,'STAGFLATION':6.4,'RECESSION':9.5}),
    ('SAN', 'Pharma', 0.7466666666666667, 7.0, 8.0,
     {'GOLDILOCKS':34.4,'REFLATION':39.5,'INFLATION':61.1,'STAGFLATION':63.6,'RECESSION':86.6}),
    ('CLAMP_HIGH', 'Energy', 1.50, 6.0, 6.0,
     {'GOLDILOCKS':12.0,'REFLATION':74.0,'INFLATION':92.0,'STAGFLATION':96.0,'RECESSION':56.0}),
    ('CLAMP_LOW', 'Technology', 0.01, 6.0, 6.0,
     {'GOLDILOCKS':88.0,'REFLATION':62.0,'INFLATION':20.0,'STAGFLATION':4.0,'RECESSION':32.0}),
)


def _regime_fixture(sec, cv, bs, pay):
    """Build a stock with NGV=100 and price chosen to produce the frozen cover."""
    return dict(fcf=8.0, shares=1.0, r=.08, price=100.0/cv,
                sector=sec, sub=(6,6,6,bs,6,pay), dil=6.0, pr=6.0)


def regime_regression_errors():
    """True regression test: compare outputs to a frozen previous-model oracle."""
    errors = []
    for name, sec, cv, bs, pay, expected in REGIME_GOLDEN:
        got = regime_scores(_regime_fixture(sec, cv, bs, pay))
        if got != expected:
            errors.append(f'{name}: regime model drift: expected {expected}, got {got}')
    return errors


def regime_book(regime, size=30):
    """Pure regime ranking. No score/risk/cover/portfolio-weight tie-breaks.

    Ticker is used only to make exact-fit ties deterministic.
    """
    if regime not in REGIMES: return []
    rows = []
    for t, d in DATA.items():
        f = fit_now(d, regime)
        if f is not None:
            rows.append((t, d, f))
    rows.sort(key=lambda x: (-x[2], x[0]))
    return rows[:size]


def fit_now(d, macro_regime):
    """The number that makes the regime column actionable: how well THIS row
       suits the regime we are ACTUALLY in, rather than the one it likes best."""
    sc = regime_scores(d)
    return sc.get(macro_regime) if (sc and macro_regime) else None

def best_regime(d):
    s = regime_scores(d)
    if not s: return (None, None)
    r = max(s, key=s.get)
    return (r, s[r])


# =====================================================================
# MID-CYCLE NGV  --  commodity producers get a number, not a refusal
#
# The old rule marked AR, DVN, CNX, AG and OXY as na because "implied
# growth is really a price deck". That was true and it was also a
# cop-out: the framework ALREADY normalises the cash line for REITs
# (AFFO) and pipelines (distributable cash flow). Refusing to do the
# same work for a producer is inconsistent.
#
# The fix is what energy analysts actually do: capitalise MID-CYCLE
# free cash flow -- the average across a full price cycle -- instead of
# whatever this year happens to be. Then report where in the cycle the
# CURRENT year sits, so the flattery is visible rather than hidden.
#
#   NGV_midcycle = (mean annual FCF over ~4 years / shares) / r
#   cycle_pos    = TTM FCF / mid-cycle FCF
#                  > 1.5  cyclical PEAK  -- cover looks better than it is
#                  < 0.7  cyclical TROUGH -- cover looks worse than it is
#
# Producers also carry a higher discount rate (10-11%) because the cash
# flow is a price bet, not an annuity.
# =====================================================================
def cycle_pos(d):
    """Producer TTM divided by mid-cycle FCF; other TTM rows are not normalized."""
    if not d.get('midcycle'): return None
    ttm, mid = d.get('fcf_ttm'), d.get('fcf')
    if ttm is None or not mid: return None
    return round(ttm / mid, 2)

def cycle_note(d):
    cp = cycle_pos(d)
    if cp is None: return ''
    if cp >= 1.5: return f'PEAK {cp:.2f}x mid-cycle &mdash; cover flatters'
    if cp <= 0.7: return f'TROUGH {cp:.2f}x mid-cycle &mdash; cover understates'
    return f'{cp:.2f}x mid-cycle'

def midcycle_from_yahoo(tk, years=4):
    """Mean annual free cash flow across `years` reported years."""
    try:
        cf = tk.cashflow
        if cf is None or cf.empty: return None, None
        idx = {str(i).strip().lower(): i for i in cf.index}
        def row(*n):
            for x in n:
                if x in idx: return cf.loc[idx[x]]
            return None
        fr = row('free cash flow')
        vals = None
        if fr is not None:
            vals = [float(v) for v in fr.iloc[:years] if v == v and v is not None]
        if not vals:
            o, c = row('operating cash flow'), row('capital expenditure')
            if o is not None and c is not None:
                vals = [float(a) + float(b) for a, b in zip(o.iloc[:years], c.iloc[:years])
                        if a == a and b == b]
        if not vals: return None, None
        return sum(vals) / len(vals), vals[0]      # (mid-cycle, most recent year)
    except Exception:
        return None, None


# =====================================================================
# PROXIMITY ALERT  --  which rows are near a price that matters
#
# Two thresholds, both derived from NGV so neither goes stale:
#   AT NGV      price <= NGV. You are paying nothing for growth at all.
#   NEAR ENTRY  within 5% of entry@60%, the GOOD-cover threshold.
#   APPROACHING within 12% of it.
# =====================================================================
def proximity(d):
    """[FIX] the first version had this inverted. A NEGATIVE gap means the price
       is already BELOW the entry level, i.e. cover already exceeds 60% -- that
       is 'clears', not 'approaching'. Approaching means falling toward it from
       above, so the gap must be positive and small."""
    n, p = ngv(d), d.get('price')
    if d.get("cash_offer") or n is None or not p: return (None, None)
    e = n / 0.60
    gap = 100 * (p/e - 1)            # >0 price above entry, <0 already through it
    if p <= n:   return ('AT NGV',      round(100*(p/n - 1), 1))   # cover >= 100%
    if gap <= 0: return ('CLEARS',      round(gap, 1))             # cover >= 60%
    if gap <= 5: return ('NEAR ENTRY',  round(gap, 1))
    if gap <= 12:return ('APPROACHING', round(gap, 1))
    return (None, round(gap, 1))

PROX_CSS = {'AT NGV':'x-atngv', 'CLEARS':'x-clear', 'NEAR ENTRY':'x-near', 'APPROACHING':'x-appr'}


# =====================================================================
# MOMENTUM -- reported, never scored
#
# The scorecard excludes technicals by design, so momentum enters as a
# column with the same standing as the insider column: informative,
# displayed, outside the weighting.
#
# It earns its place because of a specific defect in cover. Cover is
# NGV/price, so it RISES WHEN THE PRICE FALLS. A collapsing business and
# a bargain look identical in that column, and the framework has no way
# to tell them apart. Momentum is the standard diagnostic for exactly
# that confusion.
#
#   mom_12_1   twelve-month return excluding the most recent month.
#              The academic definition (Jegadeesh-Titman); the last month
#              is dropped because short-horizon returns mean-revert and
#              would work against the signal.
#   from_high  how far below the 52-week high, which is the number that
#              says how much has already been conceded.
#   DIVERGENCE cover >= 60% AND mom_12_1 <= -20%: the business standing
#              still covers most of the price AND the market is still
#              selling. That is either the best entry in the table or a
#              value trap, and the framework alone cannot say which.
# =====================================================================
def momentum(d):
    return d.get('mom_12_1')

def from_high(d):
    return d.get('from_high')

def divergence(d):
    c, mm = cover(d), d.get('mom_12_1')
    if c is None or mm is None: return False
    return c >= 0.60 and mm <= -20.0

def _fetch_momentum(tk, d):
    """Legacy momentum and separate timing diagnostics from one history pull."""
    d['timing'] = TIMING.unavailable('Adjusted daily history is unavailable.')
    try:
        h = tk.history(period='13mo', auto_adjust=True)
        if d.get('primary_perimeter_since') and h is not None and not h.empty:
            h = h.loc[d['primary_perimeter_since']:]
        try:
            d['timing'] = TIMING.calculate(h)
        except Exception as exc:
            # An optional diagnostic failure must not suppress legacy momentum.
            d['timing'] = TIMING.unavailable('Timing calculation failed: ' + type(exc).__name__)
        if h is None or h.empty or 'Close' not in h: return
        c = h['Close'].dropna()
        # Display-only trend hint next to the signal (signal_checks.py); never a score input.
        d['trend_40w'] = SIGNAL_CHECKS.falling_trend(c)
        if len(c) < 60: return
        last = float(c.iloc[-1])
        d['momentum_observed_at'] = c.index[-1].isoformat()
        d['momentum_history_start'] = c.index[0].isoformat()
        skip = 21                                    # one month of trading days
        if len(c) > skip + 200:
            start = float(c.iloc[0]); end = float(c.iloc[-skip])
            if start: d['mom_12_1'] = round(100 * (end / start - 1), 1)
        hi = float(c.max())
        if hi: d['from_high'] = round(100 * (last / hi - 1), 1)
    except Exception as exc:
        d['timing'] = TIMING.unavailable('History request or calculation failed: ' + type(exc).__name__)

# ---------------- prices ----------------


def _valid_band(b):
    """A band is usable only if it is a real interval. (0,0) is not a band --
       it is a missing one, and rejecting every price because the RANGE is
       absent confuses 'unknown' with 'wrong'."""
    try:
        lo, hi = b
        if finite_number(lo) is None or finite_number(hi) is None:
            return False
        return hi > 0 and hi > lo and lo >= 0
    except (TypeError, ValueError):
        return False

def _year_range(tk, fi):
    """fast_info key names vary by yfinance version. Try all of them, then fall
       back to a year of history."""
    for lo_k, hi_k in (('year_low','year_high'), ('yearLow','yearHigh'),
                       ('fiftyTwoWeekLow','fiftyTwoWeekHigh')):
        lo, hi = fi.get(lo_k), fi.get(hi_k)
        if lo and hi: return float(lo), float(hi)
    try:
        h = tk.history(period='1y', auto_adjust=False)
        if h is not None and not h.empty:
            return float(h['Low'].min()), float(h['High'].max())
    except Exception:
        pass
    return None, None

def bootstrap_fundamentals():
    """Fill fcf and shares from Yahoo ONLY where both are missing and the row is
       not flagged na. Marks built='yahoo-draft' so the table shows you which
       numbers are unverified. REITs (AFFO) and pipelines (DCF) already carry
       manual values and are left alone -- Yahoo's FCF line is wrong for them."""
    for t, d in DATA.items():
        # Primary packets may deliberately leave annual FCF unresolved. A Yahoo
        # fill would mix acquisition/recast periods and discard their provenance.
        if d.get('primary_perimeter_since') or d.get('fundamentals_refresh') in ('PRIMARY_REVIEW_ONLY', 'QUOTE_ONLY'):
            continue
        if d.get('midcycle'):              # producers: mean annual FCF, not TTM
            try:
                tk = yf.Ticker(d.get('yf', t))
                mid, last = midcycle_from_yahoo(tk)
                if mid and mid > 0:
                    d['fcf'] = round(mid / 1e6, 1)
                    d['fcf_ttm'] = round(last / 1e6, 1) if last else None
                    d['built'] = 'mid-cycle'
                    if not d.get('shares'):
                        fi = {}
                        try: fi = dict(tk.fast_info) or {}
                        except Exception: pass
                        sh = fi.get('shares')
                        if sh: d['shares'] = round(sh / 1e6, 2)
                else:
                    d['boot_note'] = 'mid-cycle FCF not positive across the cycle'
            except Exception as ex:
                d['boot_note'] = f'mid-cycle fetch failed: {type(ex).__name__}'
            continue
        if d.get('na') or (d.get('fcf') is not None and d.get('shares') is not None):
            continue                       # [FIX] was skipping rows where only ONE field was set
        why = []
        try:
            tk = yf.Ticker(d.get('yf', t))
            fi = {}
            try: fi = dict(tk.fast_info) or {}
            except Exception: pass
            sh = fi.get('shares')
            if not sh:
                try: sh = (tk.get_info() or {}).get('sharesOutstanding')
                except Exception: sh = None
            fcf = None
            for getter, n in ((lambda: tk.quarterly_cashflow, 4), (lambda: tk.cashflow, 1)):
                try:
                    cf = getter()
                    if cf is None or cf.empty: continue
                    idx = {str(i).strip().lower(): i for i in cf.index}
                    def row(*names):
                        for nm in names:
                            if nm in idx: return cf.loc[idx[nm]]
                        return None
                    fr = row('free cash flow')
                    if fr is not None:
                        v = [float(x) for x in fr.iloc[:n] if x == x and x is not None]
                        if v: fcf = sum(v); break
                    o, c = row('operating cash flow'), row('capital expenditure')
                    if o is not None and c is not None:
                        p = [(float(a), float(b)) for a, b in zip(o.iloc[:n], c.iloc[:n])
                             if a == a and b == b]
                        if p: fcf = sum(a + b for a, b in p); break
                except Exception:
                    continue
            if sh is None: why.append('no share count')
            if fcf is None: why.append('no cash-flow line')
            elif fcf <= 0: why.append(f'FCF negative ({fcf/1e6:,.0f}m) -> needs na="reason"')
            if why:
                d['boot_note'] = '; '.join(why)      # [FIX] surface it instead of silent continue
                continue
            d['fcf'] = round(fcf / 1e6, 1)
            d['shares'] = round(sh / 1e6, 2)
            d['built'] = 'yahoo-draft'
            if not _valid_band(d.get('sanity')):
                lo, hi = _year_range(tk, fi)
                if lo and hi: d['sanity'] = (round(lo * .5, 2), round(hi * 2, 2))
        except Exception as e:
            d['boot_note'] = f'bootstrap failed: {type(e).__name__}'


def portfolio_regime():
    """Regime fit of the BOOK, weighted by position size.

       Averaging regime scores across all 51 tickers is close to meaningless --
       the mean is set by the sector mix and barely moves. What actually changes
       as prices move is where YOUR MONEY sits on the growth/inflation grid.
       That is the line worth plotting."""
    tot = 0.0; acc = {r: 0.0 for r in REGIMES}
    for t, d in DATA.items():
        w = d.get('weight'); sc = regime_scores(d)
        if not w or not sc: continue
        tot += w
        for r in REGIMES: acc[r] += w * sc[r]
    if not tot: return {}
    return {r: round(acc[r]/tot, 1) for r in REGIMES}

def regime_history():
    """Read committed daily evidence, preserving legacy daily observations."""
    dates, series = [], {r: [] for r in REGIMES}
    for date, day in EVIDENCE.daily_records():
        pf = day.get('_portfolio')
        if not pf:                       # older snapshots: rebuild from the rows
            tot = 0.0; acc = {r: 0.0 for r in REGIMES}
            for t, m in day.items():
                if t.startswith('_'): continue
                w, rg = m.get('weight'), m.get('regime') or {}
                if not w or not rg: continue
                tot += w
                for r in REGIMES: acc[r] += w * float(rg.get(r, 0))
            if not tot: continue
            pf = {r: round(acc[r]/tot, 1) for r in REGIMES}
        dates.append(date)
        for r in REGIMES: series[r].append(pf.get(r))
    return dates, series

_LIVE_TICKERS = {}
_FIRST_TICKERS, _FIRST_PACKETS = {}, {}
FIRST_FINANCIALS_MAX = 40


def _specialized(row):
    """Rows whose financials never come from the ordinary provider packet."""
    return (row.get('fundamentals_refresh') == 'QUOTE_ONLY' or row.get('built') == 'fund'
            or row.get('sector') in ('REIT', 'Midstream', 'Banks', 'Insurance')
            or row.get('cash_flow_basis') in ('FFO_REPORTED_NOT_FCFE',
                'ISSUER_DISTRIBUTABLE_CASH_FLOW_TO_COMMON_EQUITY'))


def _usable_packet(facts):
    return bool(isinstance(facts, dict) and finite_number((facts.get('inputs') or {}).get('fcf')) is not None
                and positive_number((facts.get('inputs') or {}).get('shares')) is not None
                and facts.get('financial_currency'))


def first_financials(cache_path=None, as_of=None, ticker_factory=None):
    """Fetch companies without a stored packet before the universe is priced.

    Yahoo starts refusing requests late in the price loop on many builds. Then
    companies with a stored packet keep it, but a new company has nothing.
    """
    _FIRST_TICKERS.clear()
    _FIRST_PACKETS.clear()
    as_of = as_of or datetime.now(timezone.utc)
    try:
        cache = json.loads(Path(cache_path or 'history/_dynamic_cache.json').read_text(encoding='utf-8'))
        entries = cache['entries'] if cache.get('schema') == LIVE_ANALYSIS.VERSION else {}
        stored = {symbol for symbol, facts in entries.items()
                  if isinstance(facts, dict) and facts.get('financial_period')}
    except (OSError, ValueError, KeyError, AttributeError):
        stored = set()
    missing = [t for t, row in DATA.items() if not _specialized(row) and row.get('yf', t) not in stored]
    for ticker in missing[:FIRST_FINANCIALS_MAX]:
        symbol = DATA[ticker].get('yf', ticker)
        try:
            obj = (ticker_factory or yf.Ticker)(symbol)
            facts = LIVE_ANALYSIS.extract(obj, symbol, as_of=as_of)
        except Exception:
            continue
        if _usable_packet(facts):
            _FIRST_TICKERS[ticker], _FIRST_PACKETS[symbol] = obj, facts
    print(f'Companies without stored financials: {len(missing)}; fetched first: {len(_FIRST_PACKETS)}')
    return len(_FIRST_PACKETS)


def fetch_prices():
    _LIVE_TICKERS.clear()
    stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    for t, d in DATA.items():
        d['price'], d['price_ts'], d['price_note'] = None, None, ''
        d['timing'] = TIMING.unavailable('History not requested: no accepted quote.')
        ser = None
        d['low_radar_quote'] = None
        d['quote_observed_at'], d['quote_time_status'] = None, 'UNKNOWN'
        for field in ('mom_12_1', 'from_high', 'r_wacc', 'beta', 'wacc_inputs', 'wacc_details',
                      'momentum_observed_at', 'momentum_history_start', 'wacc_note', 'trend_40w'):
            d.pop(field, None)
        if d.get('na') and not d.get('midcycle'):
            # `na` means NGV is structurally unavailable, not that the security has no price.
            # Keep the reason separate so EPV can value rows such as AWK without suppressing
            # price/momentum data for the whole row.
            d['ngv_note'] = 'N/A: ' + d['na']
        try:
            tk = _FIRST_TICKERS.get(t) or yf.Ticker(d.get('yf', t))
            _LIVE_TICKERS[t] = tk
            observed = None
            fi = {}
            try: fi = dict(tk.fast_info) or {}
            except Exception: fi = {}
            px = fi.get('last_price')
            if px is None:
                px = fi.get('lastPrice')
            try:
                info = tk.get_info() or {}
                market_price = positive_number(info.get('regularMarketPrice'))
                market_time = positive_number(info.get('regularMarketTime'))
                if market_price and market_time and info.get('currency') == d.get('cur'):
                    observed = datetime.fromtimestamp(market_time, timezone.utc).isoformat()
                    px = market_price
            except Exception:
                pass
            if px is None:
                h = tk.history(period='5d', auto_adjust=False)
                if not h.empty and 'Close' in h:
                    ser = h['Close'].dropna()
                    if len(ser): px = float(ser.iloc[-1])
            if px is None:
                d['price_note'] = 'no quote'; continue
            px = positive_number(px)
            if px is None:
                d['price_note'] = 'REJECTED invalid quote: positive finite price required'; continue
            cur = str((info.get('currency') if observed else fi.get('currency')) or '').strip()
            if cur and cur.upper() != d.get('cur','').upper():
                d['price_note'] = f'CURRENCY {cur} != {d.get("cur")}'; continue
            band = d.get('sanity')
            if not _valid_band(band):
                lo, hi = _year_range(tk, fi)          # self-heal: build one now
                if lo and hi:
                    band = (round(lo * .5, 2), round(hi * 2, 2)); d['sanity'] = band
            if _valid_band(band):
                lo, hi = band
                if not (lo <= px <= hi):
                    d['price_note'] = f'REJECTED {px:.2f} outside {lo}-{hi}'; continue
            else:
                d['price_note'] = f'accepted UNBOUNDED at {px:.2f} - no 52w range, set sanity by hand'
            if observed:
                d['low_radar_quote'] = quote_fields(info, d.get('yf', t), d.get('cur'))
            d['price'], d['price_ts'] = float(px), stamp
            # Retrieval time is not necessarily the quote's exchange timestamp.
            d['quote_observed_at'] = observed
            d['quote_time_status'] = 'REGULAR_MARKET' if observed else 'UNKNOWN'
            if ser is not None and len(ser):
                d['quote_observed_at'] = ser.index[-1].isoformat()
                d['quote_time_status'] = 'DAILY_CLOSE'
            _fetch_momentum(tk, d)
            if WACC is not None and d.get('shares') and not d.get('primary_perimeter_since'):
                try:
                    inp = WACC.fetch(d.get('yf', t), yf=yf, ticker=tk)
                    if inp and finite_number(inp.get('beta')) is not None:
                        mc = d['price'] * d['shares'] * 1e6
                        rw, _det = WACC.compute(
                            beta=inp['beta'], market_cap=mc or inp.get('market_cap'),
                            total_debt=inp.get('total_debt'), tax_rate=inp.get('tax_rate'))
                        d['r_wacc'], d['beta'] = rw, inp['beta']
                        d['wacc_inputs'], d['wacc_details'] = inp, _det
                    else:
                        d['wacc_note'] = 'manual rate fallback: no valid beta inputs'
                except Exception as exc:
                    d['wacc_note'] = f'manual rate fallback: {type(exc).__name__}'
        except Exception as e:
            d['price_note'] = f'fetch failed: {type(e).__name__}'

class _History:
    """The one ticker method `_fetch_momentum` needs, over an already fetched frame."""
    def __init__(self, frame):
        self.frame = frame

    def history(self, **_):
        return self.frame


def last_resort_price(ticker, row, frames, as_of, get=None):
    """Alpaca's last daily close for a USD stock that neither Yahoo nor a stored quote could price.

    `frames` is filled once per build, with one request for all of them. Does nothing without the owner's keys.
    A quote rejected as invalid, in another currency or outside its band is not a missing quote and stays rejected.
    """
    def missing(d):
        note = d.get('price_note') or ''
        return (positive_number(d.get('price')) is None and d.get('cur') == 'USD'
                and (note == 'no quote' or note.startswith('fetch failed')))
    if not missing(row):
        return False
    if 'data' not in frames:
        try:
            frames['data'] = ALPACA.histories(sorted(d.get('yf', t) for t, d in DATA.items() if missing(d)), as_of, get)
        except Exception as exc:
            print(f'Alpaca unavailable: {type(exc).__name__}')
            frames['data'] = {}
    frame = frames['data'].get(row.get('yf', ticker))
    if frame is None:
        return False
    price, stamp = positive_number(float(frame['Close'].iloc[-1])), frame.index[-1].isoformat()
    band = row.get('sanity')
    if not _valid_band(band):
        year = frame.iloc[-252:]
        band = (round(float(year['Low'].min()) * .5, 2), round(float(year['High'].max()) * 2, 2))
    if (price is None or not band[0] <= price <= band[1]
            or ASSESSMENT.quote_status(dict(price=price, quote_observed_at=stamp), as_of) != 'DATED'):
        return False
    row.update(price=price, price_ts=as_of.strftime('%Y-%m-%d %H:%M UTC'), quote_observed_at=stamp, sanity=band,
               quote_time_status='DAILY_CLOSE', price_note='Yahoo unavailable: last daily close from Alpaca.')
    _fetch_momentum(_History(frame), row)
    print(f'{ticker}: Yahoo unavailable, Alpaca close of {stamp[:10]} used')
    return True


def _sec_client():
    """One rate-limited SEC client per build, or None without SEC_USER_AGENT."""
    agent = os.environ.get('SEC_USER_AGENT', '').strip()
    if not agent:
        return None
    try:
        import market_universe
        return market_universe.SecClient(agent, log=print)
    except Exception as exc:
        print('SEC client unavailable:', type(exc).__name__)
        return None


def refresh_insiders(client=None, as_of=None):
    """SEC Form 4 purchases as positioning; a failure never blocks the build."""
    import insider
    if client is None:
        agent = os.environ.get('SEC_USER_AGENT', '').strip()
        if not agent:
            print('Insider activity skipped: SEC_USER_AGENT is not set.')
            return None
        try:
            import market_universe
            client = market_universe.SecClient(agent, log=print)
        except Exception as exc:
            print('Insider activity skipped:', type(exc).__name__)
            return None
    try:
        return insider.refresh(DATA, client, as_of=as_of)
    except Exception as exc:
        print('Insider activity unavailable:', type(exc).__name__)
        return None


# Federal Reserve H.10 daily rates on FRED: series, and whether it counts USD per unit (else units per USD).
FED_FX = {'EUR': ('DEXUSEU', True), 'GBP': ('DEXUSUK', True), 'AUD': ('DEXUSAL', True), 'CNY': ('DEXCHUS', False),
          'CAD': ('DEXCAUS', False), 'CHF': ('DEXSZUS', False), 'DKK': ('DEXDNUS', False), 'HKD': ('DEXHKUS', False),
          'JPY': ('DEXJPUS', False), 'TWD': ('DEXTAUS', False), 'SEK': ('DEXSDUS', False), 'NOK': ('DEXNOUS', False),
          'KRW': ('DEXKOUS', False), 'INR': ('DEXINUS', False), 'BRL': ('DEXBZUS', False), 'MXN': ('DEXMXUS', False)}
FED_FX_MAX_AGE = 14     # days; H.10 appears weekly


def fed_fx(base, quote, as_of, fetch=None):
    """(units of quote per base, oldest rate date) from the Federal Reserve, or None. Used when Yahoo has no rate."""
    import macro

    def usd(currency):
        if currency == 'USD':
            return 1., as_of.date()
        series, per_unit = FED_FX[currency]
        day, value = max(row for row in (fetch or macro._fred)(series) if row[0] <= as_of.date().isoformat())
        day = datetime.fromisoformat(day).date()
        if (as_of.date() - day).days > FED_FX_MAX_AGE or positive_number(value) is None:
            raise ValueError('stale')
        return (value if per_unit else 1 / value), day
    try:
        (a, day_a), (b, day_b) = usd(base), usd(quote)
        return a / b, min(day_a, day_b)
    except Exception:
        return None


def _fx_rate(base, quote, cache, as_of, factory=None):
    """Quote-currency units per statement-currency unit, once per pair per build; Yahoo first, then the Fed."""
    pair = f'{base}{quote}'
    if pair not in cache:
        rate = None
        try:
            tk = factory(pair + '=X') if factory else yf.Ticker(pair + '=X')
            fi = dict(tk.fast_info) or {}
            rate = positive_number(fi.get('lastPrice') or fi.get('last_price') or fi.get('regularMarketPrice'))
        except Exception:
            rate = None
        cache[pair] = dict(pair=pair, rate=rate, observed_at=as_of.isoformat(), source='YAHOO_FX') if rate else None
        official = None if rate or factory else fed_fx(base, quote, as_of)
        if official:
            cache[pair] = dict(pair=pair, rate=official[0], observed_at=official[1].isoformat() + 'T00:00:00+00:00',
                               source='FEDERAL_RESERVE_H10')
            print(f'FX {pair}: Yahoo unavailable, Federal Reserve rate of {official[1]} used')
    return cache[pair]


def split_adjusted_shares(facts, split):
    """Scale a share count dated before a stock split to the post-split quote.

    Cover-page and balance-sheet counts keep their pre-split number until the
    next filing, while the quote is split-adjusted from the first trading day:
    Sandisk's 8-for-1 split on 20 Nov 2026 left 142.3m shares against a
    post-split price, an eighth of the market value. Only a dated count before
    the effective date is scaled; an undated or later count is left alone, so
    the adjustment stops as soon as a post-split filing arrives."""
    if not split or not positive_number(split.get('ratio')) or not split.get('effective'):
        return facts
    inputs = facts.get('inputs') or {}
    shares, asof = positive_number(inputs.get('shares')), str(facts.get('shares_asof') or '')[:10]
    if shares is None or not asof or asof >= split['effective']:
        return facts
    ratio = split['ratio']
    return dict(facts, inputs=dict(inputs, shares=shares * ratio),
                shares_basis=f"{facts.get('shares_basis') or 'UNSPECIFIED'}_X{ratio:g}_SPLIT_{split['effective']}",
                share_split_applied=dict(ratio=ratio, effective=split['effective'], pre_split_shares=shares,
                                         source=split.get('source')))


def refresh_dynamic_analysis(cache_path=None, as_of=None, ticker_factory=None, sec=None):
    """Refresh ordinary-company data, retaining dated research and last-good facts.

    The cache stores input facts, never valuation outputs. Even a fallback
    packet is repriced with this run's quote and cost-of-equity assumptions.
    Primary research/objections are not overwritten or promoted to approval.
    """
    as_of = as_of or datetime.now(timezone.utc)
    if as_of.utcoffset() is None:
        raise ValueError('Analysis cutoff requires a timezone')
    cache_path = Path(cache_path or 'history/_dynamic_cache.json')
    try:
        cache = json.loads(cache_path.read_text(encoding='utf-8'))
        if cache.get('schema') != LIVE_ANALYSIS.VERSION or not isinstance(cache.get('entries'), dict):
            cache = {}
    except (OSError, ValueError, AttributeError):
        cache = {}
    entries = cache.get('entries', {})
    primary_entries = SOURCE_REVIEW.load().get('entries', {})
    dirty = False
    counts = dict(refreshed=0, retained_newer_period=0, sec_newer_quarter=0, sec_primary=0, cached=0, unavailable=0,
                  specialized=0)
    fx_cache, alpaca_frames = {}, {}
    for ticker, row in DATA.items():
        if _specialized(row):
            if ticker_factory is None:
                last_resort_price(ticker, row, alpaca_frames, as_of)
            counts['specialized'] += 1
            continue
        symbol = row.get('yf', ticker)
        previous = entries.get(symbol)
        fetched = ASSESSMENT.timestamp(previous.get('fetched_at')) if isinstance(previous, dict) else None
        try:
            period = datetime.fromisoformat(previous.get('financial_period')).date()
        except (AttributeError, TypeError, ValueError):
            period = None
        if (not isinstance(previous, dict) or previous.get('symbol') != symbol
                or previous.get('schema') != LIVE_ANALYSIS.VERSION or fetched is None or fetched > as_of
                or period is None or period > as_of.date()):
            previous = None
        if previous is not None:
            previous = LIVE_ANALYSIS.corpay_cash_facts(previous, as_of=as_of)
        fresh = None if ticker_factory else _FIRST_PACKETS.get(symbol)
        if fresh is None:
            try:
                obj = ticker_factory(symbol) if ticker_factory else _LIVE_TICKERS.get(ticker)
                obj = obj if obj is not None else yf.Ticker(symbol)
                fresh = LIVE_ANALYSIS.extract(obj, symbol, as_of=as_of)
            except Exception:
                fresh = None
        valid = _usable_packet(fresh)
        # A provider can briefly serve an older statement set than the one
        # already stored. Never let that overwrite newer dated financials:
        # keep the newer period and take only market fields from the fetch.
        try:
            fresh_period = datetime.fromisoformat(fresh.get('financial_period')).date() if valid else None
        except (AttributeError, TypeError, ValueError):
            fresh_period = None
        regressed = (valid and previous is not None and period is not None and fresh_period is not None
                     and fresh_period < period
                     and (row.get('primary_perimeter_since') or
                          (finite_number((previous.get('inputs') or {}).get('fcf')) is not None
                           and positive_number((previous.get('inputs') or {}).get('shares')) is not None)))
        if regressed:
            market = {key: fresh[key] for key in
                      ('beta', 'quote_price', 'quote_observed_at', 'quote_type', 'short_interest', 'earnings')
                      if fresh.get(key) is not None}
            fresh = dict(previous, **market)
        if valid and fresh.get('beta') is None and previous is not None and previous.get('beta') is not None:
            # Yahoo sometimes omits beta for a night; without it the cost of
            # equity and every valuation would be suspended. Keep the last one.
            fresh = dict(fresh, beta=previous['beta'], beta_basis='CARRIED_FROM_PREVIOUS_FETCH')
        if valid:
            fresh = dict(fresh, last_earnings=LIVE_ANALYSIS.last_earnings(
                fresh, entries.get(symbol) if isinstance(entries.get(symbol), dict) else None, as_of.date()))
        if valid and sec is not None:
            was_lagging = SEC_QUARTERS.lagging(fresh, as_of.date())
            try:
                newer = SEC_QUARTERS.catch_up(fresh, symbol, sec['client'], sec['ciks'], as_of.date(), log=print,
                                              prefer=SEC_PRIMARY)
            except Exception as exc:
                print(f'SEC catch-up {symbol}: failed ({type(exc).__name__}: {str(exc)[:120]})')
                newer = None
            if newer is not None:
                fresh = newer
                counts['sec_newer_quarter' if was_lagging else 'sec_primary'] += 1
        if not valid and previous is not None and sec is not None:
            # Yahoo refused the statements: a quarter reported since then still comes from the SEC.
            try:
                newer = SEC_QUARTERS.catch_up(previous, symbol, sec['client'], sec['ciks'], as_of.date(), log=print)
            except Exception as exc:
                print(f'SEC catch-up {symbol}: failed ({type(exc).__name__}: {str(exc)[:120]})')
                newer = None
            if newer is not None:
                previous = entries[symbol] = newer
                dirty = True
                counts['sec_newer_quarter'] += 1
        facts = fresh if valid else previous or fresh
        cached = not valid and previous is not None
        if not isinstance(facts, dict):
            facts = dict(schema=LIVE_ANALYSIS.VERSION, symbol=symbol, inputs={}, currency=row.get('cur'))
        primary = primary_entries.get(ticker, {}).get('valuation', {}).get('financial_packet')
        if ((row.get('cash_offer') or row.get('primary_inputs_only')) and primary
                and 'depositary_shares' not in primary
                and (facts.get('financial_period') or '') > primary['financial_period']):
            # A new raw provider quarter lacks the issuer's acquisition-capex and share-class bridge,
            # or (primary_inputs_only) the provider carries no usable cash flow or share count at all.
            facts = {k: facts[k] for k in ('schema', 'symbol', 'currency', 'beta') if k in facts}
        if row.get('primary_perimeter_since'):
            # Even a new report with incomplete cash rows supersedes the
            # old covered window. Keep this signal when the cache supplies a quote.
            reports = [item for item in (fresh, previous) if isinstance(item, dict)
                       and item.get('symbol') == symbol and isinstance(item.get('financial_period'), str)
                       and item['financial_period'] <= as_of.date().isoformat()]
            if reports:
                latest = max(reports, key=lambda report: report['financial_period'])
                facts = dict(facts, financial_period=latest['financial_period'])
                if not valid and latest is fresh and latest['financial_period'] > (previous or {}).get('financial_period', ''):
                    entries[symbol] = latest
                    dirty = True
        facts = LIVE_ANALYSIS.prefer_primary(facts, primary, as_of=as_of,
            perimeter_since=row.get('primary_perimeter_since'))
        facts = dict(facts, midcycle=bool(row.get('midcycle')),
                     common_equity_bridge=primary_entries.get(ticker, {}).get('valuation', {}).get('common_equity_bridge'),
                     valuation_input_conflicts=SOURCE_REVIEW.valuation_input_conflicts(
                         primary_entries.get(ticker, {}).get('valuation', {}), as_of=as_of))
        quote_cur, statement_cur = facts.get('currency'), facts.get('financial_currency')
        if (quote_cur and statement_cur and quote_cur != statement_cur
                and (quote_cur, statement_cur) != ('GBp', 'GBP')):
            facts['fx'] = _fx_rate(statement_cur, quote_cur, fx_cache, as_of, ticker_factory)
        override = row.get('share_count_override')
        if override and positive_number(override.get('shares')):
            # A documented issuer share count beats a provider count that omits
            # a share class (Novo Nordisk: Yahoo carries only the B shares).
            facts = dict(facts, inputs=dict(facts.get('inputs') or {}, shares=override['shares']),
                         shares_basis='ISSUER_' + str(override.get('basis')), shares_asof=override.get('asof'))
        facts = split_adjusted_shares(facts, row.get('share_split'))
        if valid:
            entries[symbol] = fresh
            dirty = True
            counts['retained_newer_period' if regressed else 'refreshed'] += 1
        elif cached:
            counts['cached'] += 1
        else:
            counts['unavailable'] += 1
        # A transient provider failure need not erase a still-current dated
        # close. Never advance its market timestamp or use an expired quote.
        if positive_number(row.get('price')) is None and previous:
            cached_quote=dict(price=positive_number(previous.get('quote_price')),
                              quote_observed_at=previous.get('quote_observed_at'))
            cached_price=cached_quote['price']
            sanity=row.get('sanity')
            in_band=not _valid_band(sanity) or (cached_price is not None and sanity[0]<=cached_price<=sanity[1])
            if (previous.get('currency')==row.get('cur') and in_band
                    and ASSESSMENT.quote_status(cached_quote,as_of)=='DATED'):
                row.update(cached_quote,price_ts=previous.get('fetched_at'),quote_time_status='CACHED_DATED',
                    price_note='Live quote unavailable; dated cached market quote retained within 96 hours.')
        # A dated research close can bridge a feed outage on a new ADS listing.
        # It expires against the original session clock, including on later builds.
        reference = (primary or {}).get('market_reference') or {}
        stamp = ASSESSMENT.timestamp(reference.get('quote_observed_at'))
        if (facts.get('primary_current') and reference.get('currency') == quote_cur and stamp and
                0 <= (as_of - stamp).total_seconds() <= 72 * 3600):
            if ASSESSMENT.quote_status(row, as_of) != 'DATED' and positive_number(reference.get('price')):
                row.update(price=reference['price'], quote_observed_at=reference['quote_observed_at'],
                           quote_time_status='CACHED_DATED', price_note='Last verified research close.')
            if finite_number(facts.get('beta')) is None:
                facts['beta'] = reference.get('beta')
            if not (facts.get('fx') or {}).get('rate'):
                facts['fx'] = reference.get('fx')
        if ticker_factory is None:
            last_resort_price(ticker, row, alpaca_frames, as_of)
        pricing = dict(quote=dict(price=row.get('price'), observed_at=row.get('quote_observed_at')),
            risk_free=WACC.resolve_risk_free()/100., mrp=WACC.MARKET_RISK_PREMIUM/100., as_of=as_of,
            cushion_tolerance=CUSHION_TOL)
        analysis = LIVE_ANALYSIS.calculate(facts, **pricing)
        analysis['data_status'] = 'CACHED_INPUTS' if cached else 'FRESH_INPUTS' if valid else 'UNAVAILABLE'
        if facts.get('primary_current'):
            analysis['data_status'] = 'PRIMARY_INPUTS'
        elif facts.get('awaiting_perimeter_packet'):
            analysis['data_status'] = 'UNAVAILABLE'
            analysis['unverified_financial_period'] = facts.get('unverified_financial_period')
        analysis['rate_provenance'] = WACC.provenance()
        if cached and not facts.get('awaiting_perimeter_packet'):
            analysis['warnings'].append('Financial refresh failed; dated last-good inputs retained and repriced.')
        if regressed and not facts.get('awaiting_perimeter_packet'):
            if not facts.get('primary_current'):
                analysis['data_status'] = 'NEWER_PERIOD_RETAINED'
            analysis['warnings'].append('Provider returned an older financial period ('+fresh_period.isoformat()
                +'); newer dated inputs ('+period.isoformat()+') retained, market data refreshed.')
        if row.get('midcycle'):
            analysis['warnings'].append('Commodity economics still require mid-cycle normalization; reported cash scenario only.')
        if 'primary_analysis_archive' not in row:
            row['primary_analysis_archive'] = copy.deepcopy({key: value for key, value in row.items()
                if key not in ('timing', 'dynamic_analysis', 'primary_analysis_archive')})
        row.update(analysis['overlay'])
        if row.get('fcf') is not None:
            row.pop('na', None)
        row['dynamic_analysis'] = analysis
        # War case for producers: the same facts with the reported TTM treated as
        # sustainable. Shown as a scenario only; the label keeps the cycle mean.
        row.pop('spot_analysis', None)
        if row.get('midcycle'):
            row['spot_analysis'] = LIVE_ANALYSIS.calculate(dict(facts, midcycle=False), **pricing)
        # Refresh WACC's market-cap weight from this packet too. Enterprise
        # EPV uses WACC, while dynamic equity-cash scenarios use ke.
        if (analysis['metrics'].get('market_cap') and analysis['inputs'].get('debt') is not None
                and analysis['parameters'].get('beta') is not None):
            tax = (row.get('wacc_inputs') or {}).get('tax_rate')
            row['r_wacc'], row['wacc_details'] = WACC.compute(
                beta=analysis['parameters']['beta'], market_cap=analysis['metrics']['market_cap'],
                total_debt=analysis['inputs']['debt'], tax_rate=tax)
    if dirty:
        atomic_json(cache_path, dict(schema=LIVE_ANALYSIS.VERSION, entries=entries))
    return counts


EPV_CACHE_FILE = os.path.join('history', '_epv_cache.json')
EPV_CACHE_DAYS = 7


def _epv_cache_load():
    try:
        with open(EPV_CACHE_FILE, encoding='utf-8') as f:
            x = json.load(f)
            json.dumps(x, allow_nan=False)
            return x if isinstance(x, dict) else {}
    except Exception:
        return {}


def _epv_cache_fresh(rec):
    try:
        if (rec.get('inputs') or {}).get('input_schema') != EPV.INPUT_SCHEMA:
            return False
        then = datetime.fromisoformat(rec.get('asof')).replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - then
        return 0 <= age.total_seconds() < EPV_CACHE_DAYS * 86400
    except Exception:
        return False


def _epv_cache_write(cache):
    atomic_json(EPV_CACHE_FILE, cache)


def populate_epv(force=False):
    """Populate a second, normalised valuation lens without touching NGV or score.

    Annual statement inputs are cached for seven days; EPV itself is recomputed every run
    with the current WACC/manual fallback, so a changing discount rate still flows through.
    """
    if EPV is None:
        for d in DATA.values(): d['epv_note'] = 'epv.py not present'
        return
    cache = _epv_cache_load()
    dirty = False
    today = datetime.now(timezone.utc).date().isoformat()
    for t, d in DATA.items():
        d['epv_value'] = None
        for field in ('epv_inputs', 'epv_inputs_retrieved_on', 'epv_normalised_earnings',
                      'epv_net_debt', 'epv_wacc', 'epv_rate_source', 'epv_tax_source'):
            d.pop(field, None)
        d['epv_confidence'] = 'NONE'
        d['epv_confidence_score'] = 0.0
        d['epv_note'] = ''
        if d.get('built') == 'fund':
            d['epv_note'] = 'fund: company EPV not applicable'
            continue
        blocked = _epv_input_block(d)
        if blocked:
            d['epv_note'] = blocked
            continue
        sym = d.get('yf', t)
        rec = cache.get(sym) if isinstance(cache.get(sym), dict) else None
        inputs = rec.get('inputs') if (rec and not force and _epv_cache_fresh(rec)) else None
        if not inputs:
            try: inputs = EPV.fetch(sym, yf=yf)
            except Exception: inputs = None
            if inputs:
                cache[sym] = {'asof': today, 'inputs': inputs}
                dirty = True
        if not inputs:
            d['epv_note'] = 'annual statement inputs unavailable'
            continue
        inp = dict(inputs)
        d['epv_inputs'] = inp
        d['epv_inputs_retrieved_on'] = (cache.get(sym) or {}).get('asof')
        tax_override = d.get('epv_tax_rate')
        if tax_override is not None:
            inp['tax_rate'] = tax_override
            inp['tax_source'] = 'manual-epv-tax-rate'
        # EPV values enterprise cash flow and subtracts net debt. Dynamic NGV
        # values a levered FCF proxy using ke; never carry that rate into EPV.
        if d.get('dynamic_analysis') and not positive_number(d.get('r_wacc')):
            d['epv_note'] = 'Enterprise EPV requires a valid WACC; equity discount rate cannot substitute.'
            continue
        rr, rsrc = ((d['r_wacc'], 'wacc') if d.get('r_wacc') else rate_used(d))
        try:
            ans = EPV.compute(wacc=rr, **{k: inp.get(k) for k in EPV.FIELDS})
        except Exception as ex:
            ans = None
            d['epv_note'] = f'EPV compute failed: {type(ex).__name__}'
        if not ans or not math.isfinite(ans.get('epv_per_share', float('nan'))):
            if not d.get('epv_note'): d['epv_note'] = 'EPV not computable from fetched inputs'
            continue
        factor = (d.get('dynamic_analysis') or {}).get('parameters', {}).get('currency_factor', 1.)
        if factor is None:
            d['epv_note'] = 'EPV quote and financial currencies are incompatible'
            continue
        d['epv_value'] = ans['epv_per_share'] * factor
        d['epv_normalised_earnings'] = ans['normalised_earnings']
        d['epv_net_debt'] = ans['net_debt']
        d['epv_wacc'] = rr
        d['epv_rate_source'] = rsrc
        d['epv_tax_source'] = inp.get('tax_source', 'unknown')
        cf = EPV.confidence(inp, tax_overridden=(tax_override is not None))
        d['epv_confidence'] = cf['level']
        d['epv_confidence_score'] = cf['score']
        d['epv_note'] = '; '.join(cf.get('reasons') or [])
    if dirty:
        _epv_cache_write(cache)


def input_gaps(reviews=None):
    """Valuations withheld by typed input conflicts, with the issuer-bridge coverage.

    The issuer fallback (common_equity_bridge in source_reviews.json) is dated
    per reporting window. It never rolls into a newer provider window, so a
    new quarter needs a new issuer check; this list names those cases, and the
    commodity cycles valued while their current window is open."""
    try:
        entries = (SOURCE_REVIEW.load() if reviews is None else reviews).get('entries', {})
    except Exception:
        entries = {}
    gaps = {}
    for ticker, d in DATA.items():
        analysis = d.get('dynamic_analysis') or {}
        conflicts = [c.get('code') for c in analysis.get('valuation_input_conflicts') or []]
        basis = analysis.get('common_equity_basis') or {}
        bridge = ((entries.get(ticker) or {}).get('valuation') or {}).get('common_equity_bridge') or {}
        windows = sorted({f"{p.get('period')} {p.get('basis')}" for p in bridge.get('periods', [])}, reverse=True)
        window = ' '.join(str(x) for x in (analysis.get('financial_period'), analysis.get('basis')) if x) or '—'
        if conflicts or basis.get('current_window_open') or (windows and window not in windows):
            gaps[ticker] = dict(window=window, conflicts=conflicts,
                                current_window_open=bool(basis.get('current_window_open')),
                                issuer_bridge_windows=windows, issuer_bridge_current=window in windows)
    return gaps


def input_gap_box(gaps):
    rows = ''.join(
        '<tr><td class="tk">' + escape(t) + '</td><td>' + escape(g['window']) + '</td><td>'
        + escape(', '.join(g['conflicts']) if g['conflicts'] else
                 'current window open' if g['current_window_open'] else 'none')
        + '</td><td>' + escape(', '.join(g['issuer_bridge_windows']) or 'none') + '</td></tr>'
        for t, g in sorted(gaps.items()))
    return ('<div class="box"><h2>Input gaps</h2><p>Valuations withheld by typed input conflicts, and '
            'commodity cycles valued while the current window lacks a matched issuer bridge. Issuer '
            'bridges are dated per reporting window; a newer provider window needs a new issuer check.</p>'
            + ('<div class="table-scroll"><table><thead><tr><th>Ticker</th><th>Provider window</th>'
               '<th>Input conflicts</th><th>Issuer bridge windows</th></tr></thead><tbody>' + rows
               + '</tbody></table></div>' if rows else '<p>No open input gaps.</p>') + '</div>')


def data_quality():
    missing = {t: d.get('price_note') or 'no quote'
               for t, d in DATA.items() if positive_number(d.get('price')) is None}
    return {'status': 'DEGRADED' if missing else 'COMPLETE',
            'quotes_available': len(DATA) - len(missing), 'quotes_total': len(DATA),
            'missing_quotes': missing,
            'held_missing_quotes': sorted(t for t in missing if DATA[t].get('held')),
            'wacc_fallbacks': {t: d['wacc_note'] for t, d in DATA.items() if d.get('wacc_note')},
            'input_gaps': input_gaps()}


def filing_monitoring(payload=None):
    """Read source-coverage diagnostics, never a valuation input or trade gate."""
    empty = {'schema': 'filing-monitoring-v1', 'entries': {}}
    if payload is None:
        path = Path(__file__).with_name('monitoring_status.json')
        if not path.exists():
            return empty
        payload = path.read_text(encoding='utf-8')
    doc = json.loads(payload)
    if not isinstance(doc, dict) or doc.get('schema') != empty['schema']:
        raise ValueError('Invalid filing-monitoring schema')
    entries = doc.get('entries')
    if not isinstance(entries, dict):
        raise ValueError('Filing-monitoring entries must be an object')
    for ticker, entry in entries.items():
        if not isinstance(ticker, str) or not isinstance(entry, dict):
            raise ValueError('Invalid filing-monitoring entry')
        if entry.get('status') not in ('PARTIAL', 'BLOCKED', 'RESOLVED'):
            raise ValueError(f'{ticker}: invalid filing-monitoring status')
        for field in ('checked_at', 'reason', 'next_review'):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise ValueError(f'{ticker}: missing filing-monitoring {field}')
        stamp = datetime.fromisoformat(entry['checked_at'].replace('Z', '+00:00'))
        if stamp.tzinfo is None:
            raise ValueError(f'{ticker}: filing-monitoring checked_at needs a timezone')
        sources = entry.get('sources')
        if not isinstance(sources, list) or not sources:
            raise ValueError(f'{ticker}: filing-monitoring primary sources required')
        for source in sources:
            url = urlsplit(source) if isinstance(source, str) else None
            if (url is None or url.scheme != 'https' or not url.hostname or
                    url.username or url.password or any(c.isspace() for c in source)):
                raise ValueError(f'{ticker}: invalid filing-monitoring source URL')
            if url.port is not None and url.port <= 0:
                raise ValueError(f'{ticker}: invalid filing-monitoring source port')
    return doc


def validate_filing_transition(monitoring, previous):
    """An open warning needs a committed RESOLVED state before deletion."""
    for ticker, entry in previous.get('entries', {}).items():
        if (ticker in DATA and entry['status'] != 'RESOLVED' and
                ticker not in monitoring['entries']):
            raise ValueError(f'{ticker}: record RESOLVED before removing an open filing warning')


def filing_badge(ticker, monitoring):
    entry = monitoring['entries'].get(ticker)
    if not entry or entry['status'] == 'RESOLVED':
        return ''
    title = escape(f"Filing coverage {entry['status']}; checked {entry['checked_at']}: {entry['reason']}")
    return (f'<br><a class="pill x-appr" href="#filing-{escape(ticker)}" '
            f'title="{title}">FILING GAP</a>')


def filing_monitoring_box(monitoring):
    entries = {t: d for t, d in monitoring['entries'].items() if t in DATA}
    gaps = sum(d['status'] != 'RESOLVED' for d in entries.values())
    status = 'PARTIAL' if gaps else ('NO RECORDED GAPS' if entries else 'NOT RECORDED')
    lines = []
    for ticker, entry in sorted(entries.items()):
        links = ' &middot; '.join(f'<a href="{escape(url)}" target="_blank" rel="noopener">'
                                f'Primary source {i}</a>' for i, url in enumerate(entry['sources'], 1))
        lines.append(f'<div id="filing-{escape(ticker)}" style="margin-top:12px">'
                     f'<b>{escape(ticker)} &middot; {entry["status"]}</b> &middot; '
                     f'checked <span class="mono">{escape(entry["checked_at"])}</span>'
                     f'<p>{escape(entry["reason"])}</p>'
                     f'<p>Next review: {escape(entry["next_review"])}</p>{links}</div>')
    return (f'<div class="box"><h2>Filing coverage: {status}</h2>'
            f'<p>{gaps} recorded gap(s) among {len(entries)} monitored ticker(s). '
            'This records source availability at the stated check time, not a full-coverage certification '
            'for the watchlist. A filing gap calls for source review; financial inputs and valuation '
            'signals retain their recorded basis.</p>' + ''.join(lines) + '</div>')


def observation(macro, bundle, captured_at=None):
    """Prepare a validated, detached observation without writing anything."""
    errors, _ = validate_full()
    if errors:
        raise ValueError('VALIDATION FAILED: ' + '; '.join(errors))
    monitoring = filing_monitoring(bundle['sources'].get('monitoring_status.json',
                                   '{"schema":"filing-monitoring-v1","entries":{}}'))
    reviews = (SOURCE_REVIEW.load(bundle['sources']['source_reviews.json'])
               if 'source_reviews.json' in bundle['sources'] else SOURCE_REVIEW.empty())
    review_book = ASSESSMENT.load_reviews(bundle['sources'].get('assessment_reviews.json',
                                         '{"schema":"assessment-reviews-v1","entries":{}}'))
    cutoff = (ASSESSMENT.timestamp(captured_at) if isinstance(captured_at, str)
              else captured_at) or datetime.now(timezone.utc)
    notes = json.loads(bundle['sources'].get('scanner_notes.json', '{"entries":{}}'))
    assessments = {t: assessment(d, ticker=t, reviews=review_book, as_of=cutoff, notes=notes)
                   for t, d in DATA.items()}
    current_regime = macro.get('regime') if macro.get('ok') else None
    regime_weights = macro.get('regime_weights') if macro.get('ok') else None
    packet = CYCLE_SHADOW.load(bundle['sources'].get('cycle_shadow_inputs.json', '{}'))
    rec = {t: dict(price=d.get('price'), ngv=ngv(d), cover=cover(d), cushion=cushion(d),
                   opportunity=current_comparison(t,d,cycle_comparison(t,d,opportunity(d,regime=current_regime,as_of=cutoff,
                                                                                       weights=regime_weights),
                                                packet,regime=current_regime,weights=regime_weights),
                                                reviews,regime=current_regime,weights=regime_weights),
                   score=score(d), raw_verdict=legacy_verdict(t,d)[0], risk=risk(d),
                   verdict=verdict(t,d,assessed=assessments[t])[0], assessment=assessments[t],
                   regime=regime_scores(d), weight=d.get('weight'),
                   momentum=d.get('mom_12_1'), from_high=d.get('from_high'),
                   timing=d.get('timing') or TIMING.unavailable('No timing history was captured.'),
                   score_explanation=score_components(d), regime_components=regime_fit_components(d),
                   epv=epv(d), epv_cover=epv_cover(d), valuation_gap=valuation_gap(d),
                   valuation_read=valuation_read(d), epv_confidence=d.get('epv_confidence'),
                    ts=d.get('price_ts'), note=d.get('price_note'),
                    r_wacc=d.get('r_wacc'), beta=d.get('beta'),
                    wacc_clamped=(d.get('wacc_details') or {}).get('clamped'),
                    diagnostics=EVIDENCE.row_diagnostics(d, W)) for t,d in DATA.items()}
    # [FIX 2026-09-16] Archive the discount rate alongside the NGV it produced.
    # Without it no historical snapshot is reproducible: history/2026-09-16.json
    # records ngv=99.80 for AR and gives no way to recover the r that made it,
    # so a repricing cannot be distinguished from a fundamentals change after
    # the fact. For a framework whose stated design is "one input reprices the
    # book", not archiving that input is the gap that hid this bug for months.
    rec['_rates'] = (WACC.provenance() if WACC is not None else None)
    if rec['_rates'] is not None:
        rec['_rates']['live_10y'] = LIVE_10Y
    for t, d in DATA.items():
        rec[t]['war'] = WAR.case(d, opportunity, regime=current_regime, as_of=cutoff, weights=regime_weights)
    rec['_portfolio'] = portfolio_regime()
    rec['_data_quality'] = data_quality()
    rec['_filing_monitoring'] = monitoring
    rec['_source_reviews'] = reviews
    rec['_assessment_reviews'] = review_book
    for ticker, entry in monitoring['entries'].items():
        if ticker in DATA:
            rec[ticker]['filing_coverage'] = entry
    regime = macro.get('regime') if macro.get('ok') else None
    rec['_portfolio_proposal'] = (portfolio_proposal(regime, assessments=assessments)
                                  if regime in REGIMES else None)
    rec['_models'] = dict(engine='v18-opportunity', regime=REGIME_MODEL_VERSION,
                          opportunity=OPPORTUNITY.VERSION,
                          assessment=ASSESSMENT.VERSION,
                          dynamic_analysis=LIVE_ANALYSIS.VERSION,
                          regime_spec_sha256=regime_spec_sha256(),
                          growth='explicit-cash-flow-growth-v1',
                          timing=TIMING.VERSION,
                          explanations='score-explanation-v1',
                          ngv='fcf-per-share-capitalised', epv='greenwald-template-lens-v1')
    return EVIDENCE.create_record(DATA, rec, macro, rec['_models'], bundle['sha256'], captured_at)


def portfolio_proposal(regime, *, assessments=None):
    """Ten-slot planning book; the legacy raw regime book remains unchanged."""
    assessments = ({t: assessment(d, ticker=t) for t, d in DATA.items()}
                   if assessments is None else assessments)
    eligible = [item for item in regime_book(regime, len(DATA))
                if assessments[item[0]]['new_entry_eligible'] and not cushion_neg(item[1])]
    result = construct_portfolio(eligible,
                               entry_limits={t: entry_price(d) for t, d in DATA.items()},
                               approvals=assessments)
    result['eligibility'] = 'input-bound-reviewed-new-entries-only'
    result['review_required'] = [t for t in DATA if not assessments[t]['new_entry_eligible']]
    return result


def snapshot(macro=None, captured_at=None):
    """Compatibility API: archive a validated observation; never overwrite a day."""
    bundle = EVIDENCE.model_bundle(Path(__file__).parent)
    macro = read_macro() if macro is None else macro
    record = observation(macro, bundle, captured_at)
    return EVIDENCE.publish_record(record, bundle)['day']


MACRO_CLOSES = {}  # the market series downloaded first in this build, before the universe uses up Yahoo's limit
LIVE_10Y = None   # the ^TNX close this build priced on; None if the pull failed

# ---------------------------------------------------------------------
# THE ONE DECISION THIS FILE ASKS YOU TO MAKE ON PURPOSE
#
# 'spot'        price the book on the observed 10y. This is wacc.py's stated
#               design intent ("US 10y in the source workbooks") and it is the
#               default. It also imports a cyclical-peak yield into a
#               perpetuity that has no terminal value to absorb it.
# 'normalized'  price on a long-run rate instead. The SEP long-run funds rate
#               of 3.0-4.0% implies a 10y around 4.25-4.50%. This is the same
#               mid-cycle logic the framework already applies to producers,
#               turned on the discount rate -- but it is a METHOD CHANGE, not
#               a bug fix, and it should be chosen, not drifted into.
#
# Under 'normalized' the gap to spot is deliberate, so the staleness check is
# widened to tolerate it -- and still prints it as a warning on every build,
# because a declared divergence that stops being visible is how 3.67 survived.
# ---------------------------------------------------------------------
RISK_FREE_MODE = 'spot'            # 'spot' | 'normalized'
RISK_FREE_NORMALIZED = 4.40        # % -- only consulted when mode is 'normalized'
RISK_FREE_NORMALIZED_DRIFT_BP = 150


def sync_risk_free():
    """[FIX 2026-09-16] Pull the 10y BEFORE any WACC is computed and point the
       book at it. Ordering is the whole point: fetch_prices() calls
       WACC.compute() per row, so a risk-free set afterwards would stamp the
       provenance correctly and price everything at the old rate anyway."""
    global LIVE_10Y, MACRO_CLOSES
    LIVE_10Y, MACRO_CLOSES = None, {}
    if WACC is None:
        return None
    try:
        from macro import _closes
        MACRO_CLOSES = _closes() or {}
        ser = MACRO_CLOSES.get('^TNX')
        if ser is None or not len(ser):
            return None
        LIVE_10Y = float(ser.iloc[-1])
        asof = getattr(ser.index[-1], 'date', lambda: None)()
        asof = asof.isoformat() if asof else None
        if RISK_FREE_MODE == 'normalized':
            WACC.RISK_FREE_MAX_DRIFT_BP = RISK_FREE_NORMALIZED_DRIFT_BP
            WACC.set_risk_free(RISK_FREE_NORMALIZED, 'normalized-longrun', asof)
        else:
            WACC.set_risk_free(LIVE_10Y, 'live-tnx', asof)
    except Exception as e:
        print(f'  risk-free: live 10y unavailable ({e}); falling back to the literal')
    return LIVE_10Y


def run_build():
    """One macro reading shared by the report and immutable observation."""
    with EVIDENCE.build_lock():
        faults = numeric_input_faults(DATA)
        if faults:
            raise ValueError('VALIDATION FAILED: ' + '; '.join(faults))
        SOURCE_REVIEW.load()  # reject malformed review data before fetching or publishing
        ASSESSMENT.load_reviews()
        sync_risk_free()
        first_financials()
        fetch_prices()
        sec_client = _sec_client()
        sec = None
        if sec_client is not None:
            try:
                import insider
                sec = dict(client=sec_client, ciks=insider.ciks(sec_client.get_json(insider.TICKERS_URL)))
            except Exception as exc:
                print('SEC ticker map unavailable:', type(exc).__name__)
        dynamic_counts = refresh_dynamic_analysis(sec=sec)
        print('Dynamic yfinance analysis:', dynamic_counts)
        refresh_insiders(client=sec_client) if sec_client is not None else refresh_insiders()
        populate_epv()
        macro = read_macro(MACRO_CLOSES)
        # Same market-data availability as the regime reading; stored closes mean Yahoo is refusing requests.
        if macro.get('ok') and 'SPY' not in (macro.get('carried_series') or {}):
            try:
                import paper_portfolio
                import active_trading
                import codex_trading
                macro['pulse'] = MARKET_PULSE.read(universe_symbols=[d.get('yf', t) for t, d in DATA.items()],
                    tracked_symbols=sorted(set(paper_portfolio.tracked_symbols(datetime.now(timezone.utc).date()))
                                           | set(active_trading.tracked_symbols(universe=DATA))
                                           | set(codex_trading.tracked_symbols(Path(__file__).resolve().parent))))
                MARKET_PULSE.add_quote_closes(macro['pulse'], {d.get('yf', t): d for t, d in DATA.items()})
            except Exception as exc:
                print('Market pulse unavailable:', type(exc).__name__)
            try:
                import crash_monitor
                macro['crash_monitor'] = crash_monitor.read(DATA, calibration=crash_monitor.fresh_calibration())
            except Exception as exc:
                print('Crash monitor unavailable:', type(exc).__name__)
        if macro.get('pulse'):
            print('Market pulse: heat', macro['pulse'].get('heat'), 'from', sorted(macro['pulse'].get('components', {})))
        bundle = EVIDENCE.model_bundle(Path(__file__).parent)
        record = observation(macro, bundle)
        # Counts of where each company's fundamentals came from this run, kept so
        # source_health.py can tell a Yahoo outage from one missing stock.
        record['_source_health'] = dict(fundamentals=dict(dynamic_counts))
        if Path('history/_current.json').exists():
            previous = EVIDENCE.current_build()['record'].get('_filing_monitoring', {})
            validate_filing_transition(record['_filing_monitoring'], previous)
        # Rendering can fail without publishing an observation or changing index.html.
        html = build_html(macro=macro, write=False, monitoring=record['_filing_monitoring'],
                          reviews=record['_source_reviews'],
                          assessments={t: record[t]['assessment'] for t in DATA})
        published = EVIDENCE.publish_build(record, bundle, html)
        for note in published['compatibility_warnings']:
            print('   ~ ' + note, file=sys.stderr)
        # The report's forward panel consumes prior frozen evidence. New cohorts
        # become visible next run, after this validated observation is published.
        freeze_cohorts()
        return published


# =====================================================================
# VALIDATE  --  runs on every build and REFUSES to write index.html
#
# Almost every bug in this engine has been the same shape: something
# derived was presented without checking what it meant, or one thing
# changed and a dependant was not re-checked. Examples that shipped:
#   sanity=(0,0) rejected 16 correct prices as out of range
#   proximity bands were inverted, calling "already through entry" "near"
#   regime_history read _cohort.json as a daily snapshot and crashed
#   a new sector arrived unmapped and silently scored 0 affinity
#   an unguarded canvas lookup killed every later line of JavaScript
# None of those needed more care. They needed an assertion.
# =====================================================================
def validate(strict=True):
    """Back-compat wrapper: blocking problems only."""
    return validate_full()[0]


def validate_full():
    """[FIX] Returns (errors, warnings).

       v25.0 shipped with ONE list and build_html() exiting on any entry.
       The WACC-gap check was described as informational and was in fact
       build-blocking, so the first live run with real betas killed the
       deploy. A check that reports a FACT ('this beta looks odd') must not
       stop a build; only a check that proves the OUTPUT is wrong may."""
    p, warn = numeric_input_faults(DATA), []
    for name, module in (('wacc', WACC), ('epv', EPV)):
        if module is None:
            p.append(f'required module {name} is unavailable')
    if p:
        return p, warn
    secs = {d.get('sector') for d in DATA.values() if d.get('sector')}
    for r in REGIMES:
        miss = sorted(x for x in secs if x not in AFF[r])
        if miss: p.append(f'{r}: sectors unmapped -> {miss} (they would score 0 affinity silently)')
    for t, d in DATA.items():
        n = ngv(d)
        if n is not None and n < 0:
            p.append(f'{t}: NEGATIVE NGV {n:.2f} -- a negative FCF was written into the row')
        if d.get('na') and d.get('fcf') is not None and not d.get('midcycle'):
            p.append(f'{t}: flagged na but still carries fcf={d["fcf"]} -- one of them is wrong')
        if d.get('weight') and not d.get('held'):
            p.append(f'{t}: has weight={d["weight"]} but held=False')
        if d.get('held') and not d.get('weight'):
            p.append(f'{t}: held=True with no weight -- it will vanish from the portfolio panel')
        b = d.get('sanity')
        if b is not None and not _valid_band(b):
            p.append(f'{t}: sanity={b} is not a usable interval; every price will be rejected')
        if d.get('fcf') is not None and not d.get('shares'):
            p.append(f'{t}: fcf without shares -- NGV cannot be built')
    # Model regression is build-blocking: explainability is not regression testing.
    spec_hash = regime_spec_sha256()
    if spec_hash != REGIME_SPEC_EXPECTED_SHA256:
        p.append(f'regime spec changed: expected {REGIME_SPEC_EXPECTED_SHA256}, got {spec_hash}')
    p.extend(regime_regression_errors())
    for t, d in DATA.items():
        rg0 = regime_scores(d)
        if rg0:
            probe = dict(d); probe['weight'] = 999999.0
            if regime_scores(probe) != rg0:
                p.append(f'{t}: portfolio weight changes regime fit -- forbidden')
            comp = regime_fit_components(d)
            if any(comp[r]['total'] != rg0[r] for r in REGIMES):
                p.append(f'{t}: regime components do not reconcile to reported fit')
        e = epv(d)
        if e is not None and not math.isfinite(e):
            p.append(f'{t}: non-finite EPV {e}')
        if e is not None and e <= 0:
            warn.append(f'{t}: EPV <= 0 ({e:.2f}); normalised earning power/net debt needs review')
        vg = valuation_gap(d)
        if vg is not None and abs(vg) >= 1.0:
            warn.append(f'{t}: EPV/NGV divergence {vg:+.0%}; inspect normalisation and net debt')

    # [FIX 2026-09-16] The risk-free rate is the one input that reprices the
    # entire book at once, so unlike the per-row beta check below it is
    # BLOCKING: a stale rate does not report a fact about one row, it proves
    # every NGV, cover, cushion and entry price in the output is wrong.
    if WACC is not None:
        rf_err, rf_warn = risk_free_faults(WACC.provenance(), LIVE_10Y)
        p.extend(rf_err)
        warn.extend(rf_warn)
        warn.extend(clamp_saturation_faults(
            [d.get('wacc_details') for d in DATA.values()]))

    for t, d in DATA.items():
        if d.get('r_wacc') and abs(d['r_wacc'] - d.get('r', .08)) > 0.025:
            warn.append(f'{t}: WACC {100*d["r_wacc"]:.1f}% vs manual r {100*d.get("r",.08):.1f}% '
                     f'-- a {100*abs(d["r_wacc"]-d.get("r",.08)):.1f}pp gap. Check the beta '
                     f'({d.get("beta")}) before trusting the NGV.')
    w = sum(d['weight'] for d in DATA.values() if d.get('weight'))
    tgt = 100.0 - CASH_PCT          # [FIX] the first validate() run flagged this:
    if w and abs(w - tgt) > 3:      # weights cover INVESTED positions, cash is the rest
        warn.append(f'weights sum to {w:.1f}%, expected ~{tgt:.1f}% with CASH_PCT={CASH_PCT}')
    dup = {}
    for t, d in DATA.items(): dup.setdefault(d['yf'], []).append(t)
    for y, ts in dup.items():
        if len(ts) > 1: p.append(f'duplicate Yahoo symbol {y} on {ts}')
    return p, warn


# =====================================================================
# SCREEN  --  quality and regime are DIFFERENT QUESTIONS
#
# I once produced a regime screen, sorted it by cover inside each
# affinity tier, and called the top row "the strongest name on the
# list". It was the strongest on SCORE and thirteen points weaker on
# REGIME FIT than the rows below it. The tool made that easy to do,
# so the tool is what changes: a screen now requires an explicit
# purpose and ranks ONLY by that purpose. The other dimension is
# reported beside it and never used for ordering.
# =====================================================================
def screen(purpose, regime=None, min_score=None, min_cover=None, exclude_verdicts=None,
           held_only=False, limit=15,
           reviewed_only=True):
    """purpose='quality'  -> rank by score. Regime fit shown, not ranked on.
       purpose='regime'   -> rank by fit to `regime`. Score shown, not ranked on.
       purpose='duration' -> rank by cover, for a rates-up view."""
    if purpose not in ('quality', 'regime', 'duration'):
        raise ValueError("purpose must be 'quality', 'regime' or 'duration'")
    if purpose == 'regime' and regime not in REGIMES:
        raise ValueError('purpose="regime" needs regime=one of ' + str(REGIMES))
    if min_score is None and purpose == 'quality':
        min_score = 5.50
    if exclude_verdicts is None:
        exclude_verdicts = (('DO NOT ADD', 'SELL', 'AVOID', 'NO SCORE', 'NO QUOTE')
                            if purpose == 'quality' else ('NO QUOTE',))
    out = []
    for t, d in DATA.items():
        checked = assessment(d, ticker=t)
        if reviewed_only and not checked['quality_rank_eligible']:
            continue
        s, c, v = checked['model_score'], cover(d), verdict(t, d, assessed=checked)[0]
        if min_score is not None and (s is None or s < min_score): continue
        if v in exclude_verdicts: continue
        if min_cover is not None and (c is None or c < min_cover): continue
        if held_only and not d.get('weight'): continue
        fit = fit_now(d, regime) if regime else None
        aff = AFF[regime].get(d.get('sector', '')) if regime else None
        out.append(dict(t=t, score=s, cover=c, cushion=cushion(d), risk=risk(d),
                        verdict=v, sector=d.get('sector', ''), fit=fit, aff=aff,
                        review_status=checked['review_status'], rating=checked['rating'],
                        best=best_regime(d)[0], held=bool(d.get('weight')),
                        cycle=cycle_pos(d), mom=d.get('mom_12_1')))
    key = {'quality':  lambda r: -r['score'],
           'regime':   lambda r: -(r['fit'] if r['fit'] is not None else -1),
           'duration': lambda r: -(r['cover'] or 0)}[purpose]
    out.sort(key=key)
    return out[:limit]

# ---------------- render ----------------
def fmt(x, spec, dash='&mdash;'):  return dash if x is None else format(x, spec)


def growth_comparison_badge(d):
    """Explain a withdrawn comparison beside the absent cushion."""
    contract = EVIDENCE.growth_contract(d)
    if contract['status'] != 'NOT_COMPARABLE':
        return ''
    detail = (f'{d["deliver"]:+.1f}% {d.get("dl") or "untyped growth"}; '
              f'basis: {contract["basis"]}. {contract["note"]}')
    metric = {'REVENUE_PROXY': 'Revenue', 'OPERATING_PROXY': 'Operating metric',
              'EARNINGS_PROXY': 'Earnings', 'PRODUCTION': 'Production'}.get(contract['basis'], 'Growth metric')
    required = implied_growth(d)
    hurdle = (f'Required cash-flow growth: {100 * required:.1f}%.' if required is not None
              else 'Required cash-flow growth unavailable.')
    return ('<br><small class="review-note">' + escape(metric) + f' {d["deliver"]:+.1f}%<br>'
            + escape(hurdle) + '</small><details class="review-note"><summary>No CF comparison</summary>'
            + '<small>' + escape(detail)
            + '<br>No comparable cash-flow forecast: no cushion is calculated.</small></details>')


def valuation_review_badge(d):
    """Expose the existing valuation contract beside the action, without scoring it."""
    if ngv(d) is None:
        return ''
    contract = EVIDENCE.valuation_contract(d)
    if contract['status'] == 'DECLARED' and not contract['issues']:
        return ''
    names = {'financial_period': 'financial period',
             'financial_published_at': 'publication date',
             'cur': 'currency', 'shares': 'share count'}
    missing = ', '.join(names[k] for k in contract['missing']) or 'none'
    detail = (f'Cash-flow basis: {contract["cash_flow_basis"]}; '
              f'discount-rate basis: {contract["discount_rate_basis"]}; '
              f'missing: {missing}. Financial period: {d.get("financial_period") or "not established"}; '
              f'publication date: {d.get("financial_published_at") or "not established"}; '
              f'shares as of: {d.get("shares_asof") or "not established"}. {contract["note"]}')
    reasons = ' '.join(contract['issues'])
    label = ('cash-flow / rate mismatch' if contract['status'] == 'MISMATCH' else
             'equity bridge missing' if contract['equity_bridge_required'] else
             'source dates missing' if contract['missing'] else
             'normalization review' if d.get('normalization_status') == 'REVIEW_REQUIRED' else
             'cash-flow basis review')
    return ('<br><details class="review-note"><summary>Valuation: ' + label + '</summary>'
            '<small>' + escape(reasons) + '<br>' + escape(detail) + '</small></details>')


def cls(x, good, bad, invert=False):
    if x is None: return 'pr na'
    if invert: return 'pr pos' if x <= good else ('pr neg' if x >= bad else 'pr mid')
    return 'pr pos' if x >= good else ('pr neg' if x <= bad else 'pr mid')

CLOCK_CSS = {'CLOCK':'s-clock','CONC':'s-conc','DIV':'s-diverse'}
REG_CSS = {'GOLDILOCKS':'g-gold','REFLATION':'g-refl','INFLATION':'g-infl',
           'STAGFLATION':'g-stag','RECESSION':'g-rec'}

CSS = """
:root{--bg:#0c0d12;--panel:#13151d;--line:#232634;--tx:#e7e9f0;--mu:#9aa0b3;
--green:#4ecb8a;--red:#f06a6a;--amber:#e5b45c;--cyan:#5cc8d8;
--sans:'Inter','SF Pro Text',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
--mono:'JetBrains Mono','SF Mono',ui-monospace,'Roboto Mono',Menlo,Consolas,monospace;}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{background:var(--bg);color:var(--tx);margin:0;padding:24px 14px 44px;
font-family:var(--sans);font-size:15px;line-height:1.55;
-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;
text-rendering:optimizeLegibility;font-feature-settings:'cv05','ss01'}
.kicker{font-family:var(--mono);font-size:11px;letter-spacing:.16em;color:var(--cyan);
text-transform:uppercase;margin-bottom:10px}
h1{font-weight:700;font-size:32px;line-height:1.15;letter-spacing:-.02em;margin:0 0 12px}
h2{font-size:18px;font-weight:650;letter-spacing:-.01em;margin:0 0 10px}
.lede{color:#c8ccd8;max-width:68ch;margin:0 0 16px;font-size:14px;line-height:1.6}
.box{border:1px solid var(--line);border-radius:12px;padding:16px 17px;background:var(--panel);margin-bottom:16px}
.tw{overflow-x:auto;-webkit-overflow-scrolling:touch;border-radius:10px;
border:1px solid var(--line);background:var(--panel)}
table{width:100%;border-collapse:collapse;font-size:12.5px;font-variant-numeric:tabular-nums}
th{text-align:left;color:var(--mu);font-weight:600;font-size:10px;letter-spacing:.07em;
text-transform:uppercase;border-bottom:1px solid var(--line);padding:11px 7px;white-space:nowrap;
position:sticky;top:0;background:var(--panel);z-index:2}
td{border-bottom:1px solid #1a1d27;padding:9px 7px;vertical-align:middle}
tr.held{background:#141826}
tr.hit td:first-child{box-shadow:inset 3px 0 0 var(--green)}
.rk{color:var(--mu);font-family:var(--mono);font-size:11px}
.tk{font-weight:700;font-size:13.5px;letter-spacing:-.01em;white-space:nowrap;
position:sticky;left:0;background:inherit;z-index:1}
tr.held .tk{background:#141826}
thead .tk,th:nth-child(2){z-index:3}
.se{color:#868da0;font-size:11px;white-space:nowrap}
.sc{font-family:var(--mono);font-weight:600;font-size:13.5px;color:var(--green)}
.pr{font-family:var(--mono);font-size:12px;white-space:nowrap}
.pr.pos{color:var(--green)}.pr.mid{color:var(--amber)}.pr.neg{color:var(--red)}.pr.na{color:#6b7183}
.in{font-family:var(--mono);font-size:10.5px;color:var(--mu);white-space:nowrap}
.review-note{display:block;white-space:normal;min-width:140px;max-width:240px;font-size:10px;line-height:1.5;color:var(--mu)}
details>summary{cursor:pointer}details[open]>summary{margin-bottom:8px}
.pv{font-family:var(--mono);font-size:10.5px;white-space:nowrap}
.pv.exact{color:#4a5165}.pv.back-solved{color:#a07f45}.pv.est{color:#b96565}
.pv.auto{color:#5f7fa8}.pv.fund{color:#8a6ab0}.pv.mid-cycle{color:#c08a4a}
.mono{font-family:var(--mono);font-size:12px;color:#c8ccd8;white-space:nowrap}
.pill{display:inline-block;padding:3px 8px;border-radius:5px;font-size:9.5px;font-weight:700;
font-family:var(--mono);letter-spacing:.02em;white-space:nowrap}
.p-sbuy{background:#123a26;color:#66e39c;border:1px solid #1e5c3c}
.p-buy{background:#12331f;color:var(--green);border:1px solid #1d5433}
.p-hpos{background:#13202e;color:#7fb6d8;border:1px solid #23405c}
.p-hneg{background:#2b2210;color:var(--amber);border:1px solid #574318}
.p-sell{background:#331414;color:var(--red);border:1px solid #5c2020}
.empty{background:#181a22;color:#7b8195;border:1px solid #272b38}
.v-buy{background:#0f3d24;color:#5fe39a;border:1px solid #1e6b40}
.v-buymod{background:#12331f;color:var(--green);border:1px solid #1d5433}
.v-buyhi{background:#2b2210;color:var(--amber);border:1px solid #574318}
.v-trap{background:#2c1440;color:#d6a8ff;border:1px solid #543072}
.v-acc{background:#13202e;color:#7fb6d8;border:1px solid #23405c}
.v-hold{background:#181a22;color:var(--mu);border:1px solid #272b38}
.v-avoid{background:#2b1a10;color:#d08a5c;border:1px solid #573018}
.v-sell{background:#331414;color:var(--red);border:1px solid #5c2020}
.s-clock{background:#331414;color:var(--red);border:1px solid #5c2020}
.s-conc{background:#2b2210;color:var(--amber);border:1px solid #574318}
.s-diverse{background:#12331f;color:var(--green);border:1px solid #1d5433}
.g-gold{background:#123a26;color:#66e39c;border:1px solid #1e5c3c}
.g-refl{background:#12283a;color:#63c6f0;border:1px solid #1d4a6b}
.g-infl{background:#3a2c10;color:#e5b45c;border:1px solid #6b5218}
.g-stag{background:#3a1414;color:#f06a6a;border:1px solid #6b2020}
.g-rec{background:#2c1440;color:#d6a8ff;border:1px solid #543072}
.x-atngv{background:#0f3d24;color:#5fe39a;border:1px solid #1e6b40}
.x-clear{background:#13202e;color:#7fb6d8;border:1px solid #23405c}
.x-near{background:#123a26;color:#66e39c;border:1px solid #1e5c3c}
.x-appr{background:#2b2210;color:var(--amber);border:1px solid #574318}
.lock{border:1px dashed #2a7a4a;border-radius:12px;padding:16px;background:#0e1712;margin-bottom:16px}
input,select,textarea{background:#0a0b10;color:var(--tx);border:1px solid #2a2e3c;border-radius:7px;
padding:9px 11px;font-family:var(--mono);font-size:14px}
button{background:#1d5433;color:var(--green);border:1px solid #2a7a4a;border-radius:8px;
padding:10px 16px;font-weight:700;font-size:14px;font-family:var(--sans);cursor:pointer}
.foot{color:#6b7183;font-family:var(--mono);font-size:11px;line-height:1.7;
border-top:1px solid var(--line);padding-top:14px;margin-top:26px}
@media (max-width:640px){
  body{padding:18px 10px 40px;font-size:14.5px}
  h1{font-size:27px}
  h2{font-size:16.5px}
  .lede{font-size:13.5px}
  table{font-size:12px}
}
"""

# [FIX 1] THE BUG THAT SHOULD HAVE KILLED THE SCRIPT.
# In the previous version this JavaScript sat inside an f-string. Python reads a
# bare "{" in an f-string as the start of an expression, so `function f() {`
# raises SyntaxError at import time. The CSS was escaped with {{ }} but the JS
# was not. Keeping CSS and JS as PLAIN strings and concatenating is the fix --
# it also means you never have to double-brace anything again.
JS = """
const KNOWN = __TICKERS__;
const REPO = 'usubillaga/InvestorAce';

function addTicker(){
  const input  = document.getElementById('newTicker');
  const out    = document.getElementById('out');
  const link   = document.getElementById('gh');
  const button = document.getElementById('addTickerButton');
  if (!input || !out || !link) { console.error('add-ticker controls missing'); return false; }

  const t = input.value.trim().toUpperCase();
  if (!t) { out.value = 'Enter a Yahoo ticker first, e.g. ROAD or ASML.AS.'; input.focus(); return false; }
  const key = t.split('.')[0];
  if (KNOWN.includes(key)) { out.value = key + ' is already in the model.'; return false; }

  const body = [
    'Auto-add ' + t + '.', '',
    'Do not edit the title -- the workflow reads the ticker from it.', '',
    'It fetches price, shares and TTM free cash flow from Yahoo, drafts the',
    'mechanical fields and opens a tested draft PR for review.',
    '  deliver : revenue/operating proxies stay descriptive; a cushion requires',
    '            sourced cash-flow growth and deliver_basis=CASH_FLOW',
    '  clock   : CLOCK / CONC / DIV', '',
    'Negative free cash flow is written as na= with no NGV, by design.'
  ].join('\\n');

  const url = 'https://github.com/' + REPO + '/issues/new'
    + '?title=' + encodeURIComponent('add-ticker: ' + t)
    + '&body='  + encodeURIComponent(body);

  link.href = url;
  link.textContent = 'Open GitHub issue for ' + t + ' \\u2192';
  link.hidden = false;
  link.style.display = 'inline-block';
  out.value = 'Opening GitHub...\\n\\nIf it does not open, use the green link below.\\n\\n' + url;
  if (button) button.disabled = true;
  window.location.assign(url);   // not window.open -- mobile blocks popups
  return true;
}

function initTickerAdder(){
  const button = document.getElementById('addTickerButton');
  const input  = document.getElementById('newTicker');
  if (!button || !input) return;
  button.addEventListener('click', addTicker);
  input.addEventListener('keydown', function(e){
    if (e.key === 'Enter') { e.preventDefault(); addTicker(); }
  });
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initTickerAdder);
else initTickerAdder();
"""
FIT_JS = """
const FL = __FITLAB__, FV = __FITVAL__, FC = __FITCOL__;
const fitEl = document.getElementById('fitChart');
if (FL.length && window.Chart && fitEl) {
  new Chart(fitEl.getContext('2d'), {
    type: 'bar',
    data: { labels: FL, datasets: [{ data: FV, backgroundColor: FC, borderWidth: 0 }] },
    options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { min: 0, max: 100, ticks: { color: '#5e6373', font: { size: 9 } }, grid: { color: '#1a1d27' } },
                y: { ticks: { color: '#8f95a8', font: { size: 10 } }, grid: { display: false } } } }
  });
}
"""


SCAT_JS = """
const PTS = __PTS__;
window.drawPortfolioCharts = function(){
  if (window.drawRegimeHistory) window.drawRegimeHistory();
  if (window.drawSectors) window.drawSectors();
  const rwEl = document.getElementById('rwChart');
  if (PTS.length && window.Chart && rwEl && rwEl.dataset.drawn !== '1') {
  rwEl.dataset.drawn = '1';
  new Chart(rwEl.getContext('2d'), {
    type: 'scatter',
    data: { datasets: [{ data: PTS, pointRadius: 7, pointHoverRadius: 10,
      backgroundColor: PTS.map(p => p.c), borderColor: '#0c0d12', borderWidth: 1 }]},
    options: { responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false },
        tooltip: { callbacks: { label: c => c.raw.t + '  rank ' + c.raw.x + '  ' + c.raw.y.toFixed(1) + '%' } } },
      scales: {
        x: { title:{display:true,text:'rank (1 = best)',color:'#8f95a8',font:{size:10}}, min:0,
             ticks:{color:'#5e6373',font:{size:9}}, grid:{color:'#1a1d27'} },
        y: { title:{display:true,text:'weight %',color:'#8f95a8',font:{size:10}}, min:0,
             ticks:{color:'#5e6373',font:{size:9}}, grid:{color:'#1a1d27'} } } }
  });
}
};
"""


ZIEL_JS = """
const ZP = "__ZIELPAYLOAD__";
function b64utf8(s){
  return decodeURIComponent(Array.prototype.map.call(atob(s),
    c => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2)).join(''));
}
function revealZiel(){
  const section = document.getElementById('portfolio-section');
  if (section) section.open = true;
  const box = document.getElementById('zielBox');
  if (!box || box.dataset.open === '1') return;
  box.innerHTML = b64utf8(ZP);
  box.dataset.open = '1';
  if (window.drawPortfolioCharts) window.drawPortfolioCharts();
  document.dispatchEvent(new Event('investorace:portfolio'));
}
function tryZiel(){
  const el = document.getElementById('zielIn');
  const v = (el && el.value || '').trim().toLowerCase();
  if (v === 'ziel' || v === 'ziele') { if (el) el.value = ''; revealZiel(); }
}
function initZiel(){
  const b = document.getElementById('zielBtn'), i = document.getElementById('zielIn');
  if (b) b.addEventListener('click', tryZiel);
  if (i) i.addEventListener('keydown', function(e){
    if (e.key === 'Enter') { e.preventDefault(); tryZiel(); }
  });
  if ((location.hash || '').toLowerCase() === '#ziel') revealZiel();
  let buf = '';
  document.addEventListener('keydown', function(e){
    const tag = (e.target && e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea') return;      // do not eat the ticker box
    if (e.key && e.key.length === 1) {
      buf = (buf + e.key.toLowerCase()).slice(-8);
      if (buf.endsWith('ziel')) { buf = ''; revealZiel(); }
    }
  });
}
if (window.drawSectors) window.drawSectors();
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initZiel);
else initZiel();
"""


QUAD_JS = """
const QT = __TRAIL__, QH = __HEADING__;
if (QT.length && window.Chart) {
  const el = document.getElementById('quadChart');
  if (el) {
    const pts = QT.map((p,k) => ({x:p.g, y:p.i, l:p.label, q:p.quadrant, last:k===QT.length-1}));
    const lim = Math.max(6, Math.ceil(Math.max(...pts.flatMap(p=>[Math.abs(p.x),Math.abs(p.y)]))*1.35));
    // four quadrants painted behind the path, so the position reads at a glance
    const quads = {
      id:'quads',
      beforeDatasetsDraw(c){
        const {ctx, chartArea:a, scales:{x,y}} = c;
        const zx = x.getPixelForValue(0), zy = y.getPixelForValue(0);
        const fill = (x0,y0,x1,y1,col) => { ctx.save(); ctx.fillStyle=col;
          ctx.fillRect(x0, y0, x1-x0, y1-y0); ctx.restore(); };
        fill(zx, a.top, a.right, zy, 'rgba(99,198,240,.10)');   // g+ i+  reflation
        fill(zx, zy, a.right, a.bottom, 'rgba(102,227,156,.10)'); // g+ i-  goldilocks
        fill(a.left, a.top, zx, zy, 'rgba(240,106,106,.11)');   // g- i+  stagflation
        fill(a.left, zy, zx, a.bottom, 'rgba(214,168,255,.10)'); // g- i-  recession
        ctx.save();
        ctx.strokeStyle='#2a2e3c'; ctx.lineWidth=1;
        ctx.beginPath(); ctx.moveTo(a.left,zy); ctx.lineTo(a.right,zy);
        ctx.moveTo(zx,a.top); ctx.lineTo(zx,a.bottom); ctx.stroke();
        ctx.font='600 11px Inter, sans-serif'; ctx.textAlign='center';
        ctx.fillStyle='#63c6f0'; ctx.fillText('REFLATION',  (zx+a.right)/2, a.top+18);
        ctx.fillStyle='#f06a6a'; ctx.fillText('STAGFLATION',(a.left+zx)/2,  a.top+18);
        ctx.fillStyle='#66e39c'; ctx.fillText('GOLDILOCKS', (zx+a.right)/2, a.bottom-10);
        ctx.fillStyle='#d6a8ff'; ctx.fillText('RECESSION',  (a.left+zx)/2,  a.bottom-10);
        ctx.restore();
      }
    };
    new Chart(el.getContext('2d'), {
      type:'scatter',
      data:{ datasets:[{
        data: pts, showLine:true, borderColor:'#e7e9f0', borderWidth:2,
        pointBackgroundColor: pts.map(p => p.last ? '#ffffff' : 'rgba(231,233,240,.55)'),
        pointBorderColor: pts.map(p => p.last ? '#0c0d12' : 'transparent'),
        pointBorderWidth: pts.map(p => p.last ? 3 : 0),
        pointRadius: pts.map((p,k) => p.last ? 9 : 3 + k*0.8),
        pointHoverRadius: 11, tension:.25
      }]},
      options:{ responsive:true, maintainAspectRatio:false, animation:false,
        plugins:{ legend:{display:false},
          tooltip:{ callbacks:{ label: c =>
            c.raw.l + ' &middot; growth ' + c.raw.x.toFixed(1) + '% &middot; inflation ' +
            c.raw.y.toFixed(1) + '% &middot; ' + c.raw.q }}},
        scales:{
          x:{ min:-lim, max:lim, title:{display:true,text:'growth impulse  (S&P + copper, 6m)',
              color:'#9aa0b3',font:{size:11}}, ticks:{color:'#6b7183',font:{size:10}},
              grid:{color:'#171a23'} },
          y:{ min:-lim, max:lim, title:{display:true,text:'inflation impulse  (oil + 10y, 6m)',
              color:'#9aa0b3',font:{size:11}}, ticks:{color:'#6b7183',font:{size:10}},
              grid:{color:'#171a23'} } }
      },
      plugins:[quads]
    });
  }
}
"""


SEC_JS = """
const SD = __SECDATES__, SP = __SECPATHS__, SC = __SECCOLS__;
window.drawSectors = function(){
  const el = document.getElementById('secChart');
  if (!el || !window.Chart || !SD.length || el.dataset.drawn === '1') return;
  el.dataset.drawn = '1';
  new Chart(el.getContext('2d'), {
    type: 'line',
    data: { labels: SD, datasets: Object.keys(SP).map(k => ({
      label: k, data: SP[k], borderColor: SC[k], backgroundColor: 'transparent',
      borderWidth: k === 'SPY' ? 3 : 1.6, borderDash: k === 'SPY' ? [] : [],
      pointRadius: 0, tension: .2 })) },
    options: { responsive: true, maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: { legend: { labels: { color: '#9aa0b3', font: { size: 10 },
                 boxWidth: 11, usePointStyle: true } } },
      scales: { x: { ticks: { color: '#5e6373', font: { size: 9 }, maxTicksLimit: 8 },
                     grid: { color: '#171a23' } },
                y: { type: 'logarithmic', ticks: { color: '#5e6373', font: { size: 9 } },
                     grid: { color: '#171a23' },
                     title: { display: true, text: 'rebased to 100', color: '#9aa0b3',
                              font: { size: 10 } } } } }
  });
};
"""

CHART_JS = """
const RD = __DATES__, RS = __SERIES__;
window.drawRegimeHistory = function(){
  const el = document.getElementById('regimeChart');
  if (!el || !window.Chart || el.dataset.drawn === '1') return;
  el.dataset.drawn = '1';
  if (!RD.length) {
    const n = document.getElementById('chartNote');
    if (n) n.textContent = 'No history yet. The line appears once history/ has two or more daily snapshots.';
    return;
  }
  new Chart(el.getContext('2d'), {
    type: 'line',
    data: { labels: RD, datasets: [
      {label:'Goldilocks', data:RS.GOLDILOCKS,  borderColor:'#66e39c', backgroundColor:'transparent', tension:.3, borderWidth:2},
      {label:'Reflation',  data:RS.REFLATION,   borderColor:'#63c6f0', backgroundColor:'transparent', tension:.3, borderWidth:2},
      {label:'Inflation',  data:RS.INFLATION,   borderColor:'#e5b45c', backgroundColor:'transparent', tension:.3, borderWidth:2},
      {label:'Stagflation',data:RS.STAGFLATION, borderColor:'#f06a6a', backgroundColor:'transparent', tension:.3, borderWidth:2},
      {label:'Recession',  data:RS.RECESSION,   borderColor:'#d6a8ff', backgroundColor:'transparent', tension:.3, borderWidth:2}
    ]},
    options: { responsive:true, maintainAspectRatio:false,
      plugins:{ legend:{ labels:{ color:'#8f95a8', font:{size:10}, boxWidth:12 } } },
      scales:{ x:{ ticks:{color:'#5e6373', font:{size:9}}, grid:{color:'#1a1d27'} },
               y:{ min:0, max:100, ticks:{color:'#5e6373', font:{size:9}}, grid:{color:'#1a1d27'} } } }
  });
};
"""

def economic_line(M):
    """The official-data half of the regime reading, with dates, or an explicit fallback."""
    E = M.get('economic') or {}
    if M.get('regime_basis') != 'MARKET_AND_ECONOMIC_DATA':
        return 'Economic data unavailable; market-only reading.'
    parts = []
    if E.get('cpi_yoy') is not None:
        parts.append(f'US CPI y/y {E["cpi_yoy"]:.1f}% ({E.get("cpi_yoy_3m_change", 0):+.2f}pp over 3 months, {E.get("cpi_date", "")})')
        if E.get('carried'):
            parts.append('carried forward from the last stored reading (missing today): '
                         + ', '.join(f'{k} {v}' for k, v in sorted(E['carried'].items())))
        if E.get('cpi_bridged_months'):
            parts.append('CPI not published for ' + ', '.join(E['cpi_bridged_months'])
                         + ' (shutdown): bridged by the neighbouring months')
    if E.get('unemployment') is not None:
        parts.append(f'unemployment {E["unemployment"]:.1f}% (gap {E.get("unemployment_gap", 0):+.2f}pp, {E.get("unemployment_date", "")})')
    if E.get('payrolls_3m_avg_thousands') is not None:
        parts.append(f'payrolls {E["payrolls_3m_avg_thousands"]:+.0f} thousand per month (3-month average, {E.get("payrolls_date", "")})')
    parts.append(f'growth score {M.get("growth_score") or 0:+.2f}')
    parts.append(f'inflation score {M.get("inflation_score") or 0:+.2f}')
    parts.append(f'market-only reading: {M.get("market_regime") or "&mdash;"}')
    return 'Economic data (FRED): ' + ' &middot; '.join(parts)


def regime_input_line(M):
    """What the classifier actually read: the smoothed impulses and the boundary margin."""
    R = M.get('regime_input') or {}
    if R.get('basis') == 'MEAN_OF_SESSIONS':
        text = (f'Regime input: market impulses averaged over the last {R["sessions"]} sessions '
                f'({R.get("start") or ""} to {R.get("end") or ""}) &middot; growth impulse '
                f'{R["growth"]:+.1f}% &middot; inflation impulse {R["inflation"]:+.1f}%')
    elif R.get('basis') == 'LATEST_CLOSE':
        text = 'Regime input: latest close only; the 21-session mean is unavailable.'
    else:
        return ''
    if M.get('carried_series'):
        text = (f'Live market series unavailable: regime read from stored closes up to '
                f'{min(M["carried_series"].values())} &middot; ') + text
    margin = M.get('regime_margin')
    if margin is not None:
        text += f' &middot; margin to the nearest regime boundary {margin:.2f}'
        if margin < 0.05:
            text += ' &middot; near a boundary: small input changes can move the regime'
    weights = {r: w for r, w in (M.get('regime_weights') or {}).items() if isinstance(w, (int, float))}
    if len(weights) > 1:
        shown = ' &middot; '.join(f'{r} {100 * w:.0f}%' for r, w in
                                  sorted(weights.items(), key=lambda kv: -kv[1]) if w >= 0.005)
        text += ('<br>Regime weights for the macro fit (one month of observed score volatility, '
                 'not a forecast): ' + shown)
    return text


def build_html(macro=None, write=True, monitoring=None, reviews=None, assessments=None):
    errors, warnings = validate_full()
    for w_ in warnings:
        print('   ~ ' + w_, file=sys.stderr)
    if errors:
        print('VALIDATION FAILED - index.html NOT written:', file=sys.stderr)
        for p_ in errors: print('   ! ' + p_, file=sys.stderr)
        raise SystemExit(1)
    monitoring = filing_monitoring() if monitoring is None else monitoring
    reviews = SOURCE_REVIEW.load() if reviews is None else reviews
    assessments = ({t: assessment(d, ticker=t) for t, d in DATA.items()}
                   if assessments is None else assessments)
    M = read_macro() if macro is None else macro
    cur_reg = M.get('regime') if M.get('ok') else None
    eurusd = SIGNAL_CHECKS.eurusd_from_pulse((M or {}).get('pulse'))
    opportunities = {t: opportunity(d,regime=cur_reg,weights=M.get('regime_weights') if M.get('ok') else None)
                     for t,d in DATA.items()}
    packets = CYCLE_SHADOW.load()
    opportunities = {t: current_comparison(t,DATA[t],cycle_comparison(t,DATA[t],idea,packets,regime=cur_reg,
                        weights=M.get('regime_weights') if M.get('ok') else None),reviews,regime=cur_reg,
                        weights=M.get('regime_weights') if M.get('ok') else None)
                     for t,idea in opportunities.items()}
    rows = []
    card_overrides = CARD_OVERRIDE.load()
    ranked = sorted(DATA.items(), key=lambda kv: OPPORTUNITY.rank_order(opportunities[kv[0]], kv[0]))
    for i,(t,d) in enumerate(ranked, 1):
        checked = assessments[t]
        idea = opportunities[t]
        s, rk, c, cu, eg = checked['model_score'], risk(d), cover(d), cushion(d), entry_gap(d)
        bn, bc = band(s); vn, vc = verdict(t, d, assessed=checked)
        dynamic = d.get('dynamic_analysis')
        score_note = (f'<br><small>Calculated model · {escape(dynamic.get("basis") or "")} '
                      f'{escape(dynamic.get("financial_period") or "")}</small>' if dynamic else
                      f'<br><small>Legacy total {score(d):.2f}</small>' if score(d) is not None else '')
        score_note += f'<br><small><span data-assessment-field="coverage">{checked["coverage_weight"]:.0%}</span> category coverage</small>'
        note = d.get('price_note','')
        ticker_label = ('<a href="enagas.html">ENG</a>' if t == 'ENG' else escape(t))
        ticker_label += (f'<br><small><a href="scanner.html?view=universe&amp;ticker={urlquote(t, safe="")}">'
                         'Current analysis</a></small>')
        if d.get('deep_dive'):
            ticker_label += f'<br><small><a href="{escape(d["deep_dive"], quote=True)}">Deep dive · ES / EN / DE</a></small>'
        ticker_label += (f'<br><small><a data-company-pdf="{escape(t)}" href="{pdf_urls(t)["en"]}" '
                         'download aria-label="Download company PDF">Download PDF</a></small>')
        rows.append(
          '<tr data-assessment="%s" data-dashboard-held="%s" data-dashboard-search="%s"%s>' % (
              escape(t), '1' if positive_number(d.get('weight')) else '0',
              escape(' '.join(str(v) for v in (t, d.get('yf', ''), d.get('name', ''), d.get('sector', ''),
                  reviews.get('entries', {}).get(t, {}).get('issuer', ''))), quote=True),
              ' class="hit"' if proximity(d)[0] else '')
          + f'<td class="rk">{i}</td>'
          + f'<td class="tk">{ticker_label}{filing_badge(t, monitoring)}{SOURCE_REVIEW.dcf_badge(t, reviews)}</td>'
          + f'<td class="se">{d.get("sector","")}{OPPORTUNITY_VIEW.tags(idea)}</td>'
          + f'<td class="sc" data-opportunity="{escape(t)}">{OPPORTUNITY_VIEW.score(idea)}'
          + OPPORTUNITY_VIEW.metrics(idea)
          + f'<details class="opportunity-legacy"><summary>Legacy model</summary><span data-assessment-field="model_score">{fmt(s,".2f")}</span>{score_note}</details></td>'
          + ('<td>' + CARD_OVERRIDE.pill(card_overrides[t])
             + CARD_OVERRIDE.wrap_model(f'<span data-assessment-field="model_band" class="pill {bc}">{bn}</span>') + '</td>'
             if t in card_overrides else
             f'<td><span data-assessment-field="model_band" class="pill {bc}">{bn}</span><br><small>Model band only</small></td>')
          + f'<td class="{cls(rk,2.4,3.3,invert=True)}">{fmt(rk,".1f")}</td>'
          + f'<td data-opportunity="{escape(t)}">' + (CARD_OVERRIDE.pill(card_overrides[t]) + CARD_OVERRIDE.wrap_model(OPPORTUNITY_VIEW.signal(idea))
                                                        if t in card_overrides else OPPORTUNITY_VIEW.signal(idea))
          + SIGNAL_CHECKS.html(t, idea, d.get('trend_40w'), d.get('cur'), eurusd=eurusd)
          + (f'<br><small>Cash offer</small> {idea["cash_offer"]["price"]:.2f} {escape(d["cur"])}'
             f'<br><small>Gross spread at archived close</small> {fmt(idea["cash_offer"]["spread_pct"], "+.2f")}%'
             f'<br><small>Offer terms reviewed</small> {escape(idea["cash_offer"]["reviewed"])}'
             if idea.get('cash_offer') else '')
          + f'<details class="opportunity-legacy"><summary>Review status</summary><span data-assessment-field="verdict" class="pill {vc}">{vn}</span>{valuation_review_badge(d)}</details></td>'
          + f'<td class="{cls(None if c is None else c*100,60,35)}">{fmt(None if c is None else c*100,".0f")}%</td>'
          + f'<td class="{cls(cu,0.0001,-0.0001)}">{fmt(cu,"+.1f")}{growth_comparison_badge(d)}</td>'
          + f'<td class="{cls(None if eg is None else eg*100,0,-0.0001)}">{fmt(None if eg is None else eg*100,"+.0f")}%</td>'
          + f'<td><span class="pill {CLOCK_CSS.get(d.get("clock"),"s-conc")}">{d.get("clock") or ""}</span></td>'
          + f'<td class="in">{SOURCE_REVIEW.insider_cell(t, reviews)}</td>'
          + (lambda mm, fh: '<td class="mono">'
             + (f'<span class="{cls(mm,10,-15)}">{mm:+.0f}%</span>' if mm is not None else '<span class="pr na">&mdash;</span>')
             + (f'<br><span style="font-size:10px;color:#7b8195">{fh:+.0f}% off high</span>' if fh is not None else '')
             + ('<br><span class="pill x-appr">DIVERGENCE</span>' if divergence(d) else '')
             + '</td>')(momentum(d), from_high(d))
          + f'<td data-opportunity="{escape(t)}">{OPPORTUNITY_VIEW.fit(idea)}</td>'
          + f'<td class="mono">{fmt(ngv(d),",.2f")}</td>'
          + (lambda ev, ec: f'<td class="mono">{fmt(ev,",.2f")}'
             + (f'<br><span style="font-size:10px;color:#7b8195">{ec}</span>' if ev is not None else '')
             + '</td>')(epv(d), d.get('epv_confidence',''))
          + (lambda vg, vr: '<td class="mono">'
             + ((f'<span class="{valuation_gap_class(d)}">{vg:+.0%}</span>') if vg is not None else '&mdash;')
             + (f'<br><span style="font-size:10px;color:#7b8195">{vr}</span>' if vr else '')
             + '</td>')(valuation_gap(d), valuation_read(d))
          + f'<td class="mono">{fmt(entry_price(d),",.2f")}</td>'
          + (lambda pf, gp: f'<td class="mono">{fmt(d.get("price"),",.2f")}'
             + (f'<br><span class="pill {PROX_CSS[pf]}">{pf} {gp:+.1f}%</span>' if pf else ''))(*proximity(d))
          + f'{""}'
          + (f'<br><span style="color:#f06a6a;font-size:10px">{escape(note)}</span>' if note else '')
          + '</td>'
          + f'<td class="mono" style="font-size:10px;color:#7b8195">{d.get("price_ts") or ""}</td>'
          + (lambda rr, src: f'<td class="pv {d.get("built","exact")}">{d.get("built","exact")}'
             + '<br><span style="font-size:10px;color:'
             + ('#5cc8d8' if src == 'wacc' else '#7b8195')
             + (f'">r {100*rr:.2f}% {src}</span>' if rr is not None else '">Rate unavailable</span>'))(*rate_used(d))
          + (f'<br><span style="color:#e5b45c;font-size:10px">{cycle_note(d)}</span>' if cycle_note(d) else '')
          + ('<br><span class="pill x-appr">NORMALIZATION REVIEW</span>'
             if d.get('normalization_status') == 'REVIEW_REQUIRED' else '')
          + '</td></tr>')

    stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    priced = sum(1 for d in DATA.values() if d.get('price') is not None)
    withngv = sum(1 for d in DATA.values() if ngv(d) is not None)
    na = sum(1 for d in DATA.values() if d.get('na'))
    issues = {t: d['price_note'] for t,d in DATA.items() if d.get('price_note')}
    for t,d in DATA.items():
        if d.get('boot_note'):
            issues[t] = '; '.join(filter(None, (issues.get(t), 'NGV: ' + d['boot_note'])))

    js = JS.replace('__TICKERS__', json.dumps(sorted(DATA.keys())))
    fits = sorted(((t, fit_now(d, cur_reg)) for t, d in DATA.items()), key=lambda kv: -(kv[1] or -1))
    fits = [(t, v) for t, v in fits if v is not None][:15]
    FIT_COL = {'GOLDILOCKS':'#66e39c','REFLATION':'#63c6f0','INFLATION':'#e5b45c',
               'STAGFLATION':'#f06a6a','RECESSION':'#d6a8ff'}
    bar = FIT_COL.get(cur_reg, '#5cc8d8')
    js += (QUAD_JS.replace('__TRAIL__', json.dumps(M.get('trail') or []))
                  .replace('__HEADING__', json.dumps(M.get('heading') or {})))
    SEC = sector_performance(10)
    SECCOL = {'XLK':'#63c6f0','XLV':'#66e39c','XLE':'#e5b45c','XLF':'#8f9bd6','XLP':'#c88a5c',
              'XLY':'#d6a8ff','XLI':'#8ad6c0','XLB':'#c0a86a','XLU':'#7fb6d8','XLRE':'#f06a6a',
              'XLC':'#a0d67f','SPY':'#e7e9f0'}
    js += (SEC_JS.replace('__SECDATES__', json.dumps(SEC.get('dates', [])))
                 .replace('__SECPATHS__', json.dumps(SEC.get('paths', {})))
                 .replace('__SECCOLS__', json.dumps(SECCOL)))
    rdates, rser = regime_history()
    js += CHART_JS.replace('__DATES__', json.dumps(rdates)).replace('__SERIES__', json.dumps(rser))
    ranked_all = sorted(((t, d) for t, d in DATA.items() if assessments[t]['quality_rank_eligible']),
                        key=lambda kv: (-assessments[kv[0]]['rating_score'], kv[0]))
    rank_of = {t: i for i, (t, _) in enumerate(ranked_all, 1)}
    pts = sorted([dict(x=rank_of[t], y=d['weight'], t=t,
                 c=('#4ecb8a' if rank_of[t] <= 6 else '#e5b45c' if rank_of[t] <= 15 else '#f06a6a'))
                 for t, d in DATA.items() if d.get('weight') and t in rank_of], key=lambda p: p['x'])
    js += SCAT_JS.replace('__PTS__', json.dumps(pts))
    js += (FIT_JS.replace('__FITLAB__', json.dumps([t for t, _ in fits]))
                 .replace('__FITVAL__', json.dumps([v for _, v in fits]))
                 .replace('__FITCOL__', json.dumps([bar]*len(fits))))
    pf = portfolio_regime()
    pf_txt = ' &middot; '.join(f'<b>{r.title()}</b> {v:.0f}' for r, v in
                        sorted(pf.items(), key=lambda kv: -kv[1])) if pf else 'no cover yet'
    FW = forward_run()
    if FW.get('ok') and FW.get('signals'):
        pick = 'score' if 'score' in FW['signals'] else list(FW['signals'])[0]
        P = FW['signals'][pick]
        head_fw = (f'<div class="lede" style="margin-bottom:8px">Cohorts frozen '
                   f'<b>{FW["frozen_on"]}</b> &middot; <b>{FW["obs"]}</b> observations against a '
                   f'<b>{FW["floor"]}</b>-day floor. Top quintile minus bottom, equal-weighted. '
                    f'{FW.get("n_tests", 4)} signals are tested, so the threshold is Bonferroni-adjusted to '
                    f'|t| &ge; {FW.get("z_crit", 2.50):.2f}.</div>')
        srows = ''.join(
            f'<tr><td class="tk">{k}</td>'
            f'<td class="{cls(v["spread_pct"],0.0001,-0.0001)}">{v["spread_pct"]:+.1f}%</td>'
            f'<td class="{cls(v.get("annualised_pct"),0.0001,-0.0001)}">'
            f'{(("%+.1f%%" % v["annualised_pct"]) if v.get("annualised_pct") is not None else "&mdash;")}</td>'
            f'<td class="mono">{v["daily_bp"]:+.2f}bp</td><td class="mono">{v["t"]:+.2f}</td>'
            f'<td class="mono">{(str(v["years_needed"]) + "y") if v["years_needed"] else "&mdash;"}</td>'
            f'<td><span class="pill {"v-buy" if v["verdict"]=="RANKS" else "v-sell" if v["verdict"]=="RANKS INVERSELY" else "v-hold"}">{v["verdict"]}</span></td></tr>'
            for k, v in FW['signals'].items())

        mrows = ''.join(
            f'<tr><td class="mono">{m["period"]}</td><td class="mono">{m["top"]:+.2f}%</td>'
            f'<td class="mono">{m["bot"]:+.2f}%</td>'
            f'<td class="{cls(m["spread"],0.0001,-0.0001)}">{m["spread"]:+.2f}%</td>'
            f'<td class="mono" style="color:#5e6373">{m["obs"]}</td></tr>'
            for m in reversed(P.get('monthly', [])))
        yrows = ''.join(
            f'<tr><td class="mono"><b>{y["period"]}</b></td><td class="mono">{y["top"]:+.2f}%</td>'
            f'<td class="mono">{y["bot"]:+.2f}%</td>'
            f'<td class="{cls(y["spread"],0.0001,-0.0001)}"><b>{y["spread"]:+.2f}%</b></td>'
            f'<td class="mono" style="color:#5e6373">{y["obs"]}</td></tr>'
            for y in reversed(P.get('yearly', [])))
        SB = P.get('stability')
        sb_txt = ('' if not SB else
            f'<div class="lede" style="margin-top:10px;margin-bottom:0"><b>Stability {SB["rho"]:.3f}</b> '
            f'&mdash; {SB["pct_positive"]:.0f}% of {SB["months"]} months positive, dispersion '
            f'{SB["dispersion"]:.2f}pp, worst month {SB["worst"]:+.2f}%. Reads as '
            f'<b>{SB["reads"]}</b>. This is the paper&rsquo;s regime gate applied to the monthly '
            f'spreads: a result that comes from one lucky month scores low here even when the '
            f'cumulative number looks strong.</div>')
        per = ('' if not (mrows or yrows) else
            f'<h2 style="margin-top:16px">Month by month &mdash; <span class="mono">{pick}</span></h2>'
            '<div class="lede" style="margin-bottom:8px">Reading twelve monthly cells is twelve '
            'more looks at the same data. <b>One good month is noise.</b> Read the stability line '
            'under the table, not the best row in it.</div>'
            '<table><thead><tr><th>Period</th><th>Top</th><th>Bottom</th><th>Spread</th>'
            f'<th>Days</th></tr></thead><tbody>{yrows}{mrows}</tbody></table>{sb_txt}')

        fw_box = ('<div class="box"><h2>Does the scorecard actually rank?</h2>' + head_fw +
                  '<table><thead><tr><th>Signal</th><th>Cumulative</th><th>Annualised</th>'
                  '<th>Per day</th><th>t</th><th>Years to sig.</th><th>Verdict</th></tr></thead>'
                  f'<tbody>{srows}</tbody></table>' + per +
                  '<div class="lede" style="font-size:12px;margin-top:10px">Forward test, not a '
                  'backtest. Cohorts were fixed before any of these prices existed. '
                  '<b>Re-freezing them after reading this destroys the test.</b></div></div>')
    else:
        fw_box = ('<div class="box"><h2>Does the scorecard actually rank?</h2>'
                  f'<div class="lede">{FW.get("note","")} &mdash; cohorts freeze on the first run '
                  'and the test accumulates from there.</div></div>')

    if M.get('ok'):
        legs = ''.join(f'<div class="mono" style="font-size:10px">&middot; {x}</div>' for x in M['recession_legs'])
        det = ' &middot; '.join(f'{k} {v:+.1f}%' for k, v in M['detail'].items() if v is not None)
        macro_box = (
          f'<div class="box" style="border-color:#4a3566;background:#15111d">'
          f'<h2>Regime now: <span class="pill {REG_CSS.get(cur_reg,"empty")}">{cur_reg}</span></h2>'
          f'<div class="lede" style="margin-bottom:8px">Read off market and official economic data, not opinion. '
          f'<b>Growth impulse {M["growth"]:+.1f}%</b> (S&amp;P + copper, 6-month) &middot; '
          f'<b>Inflation impulse {M["inflation"]:+.1f}%</b> (oil + 10-year, 6-month).<br>'
          f'<span class="mono" style="font-size:10px">{det}</span></div>'
          f'<div class="lede" style="margin-bottom:8px">{economic_line(M)}</div>'
          + (f'<div class="lede" style="margin-bottom:8px">{regime_input_line(M)}</div>'
             if regime_input_line(M) else '') +
          f'<div class="lede" style="margin-bottom:6px">'
           f'VIX <b>{fmt(M.get("vix"), ".1f")} &mdash; {M.get("vix_state") or "unavailable"}</b>'
          + (' &middot; tranche rule fires above 25' if (M["vix"] or 0) > 25 else '')
          + (f' &middot; breadth {M["breadth"]}' if M.get('breadth') else '')
          + f' &middot; recession score <b>{M["recession_score"]}/100</b></div>{legs}'
          + (lambda H, T: '' if not (H and T) else
             f'<div class="lede" style="margin-top:12px;margin-bottom:6px">Path over the last '
             f'twelve months, each dot the same statistic read at an earlier date. Growth impulse '
             f'moved <b>{H["dg"]:+.1f}pp</b> and inflation <b>{H["di"]:+.1f}pp</b> across the last '
             f'two readings &mdash; ' +
             (f'<b>{H["note"]}</b> inside {H["toward"]}.' if H['note'] in ('holding','stalled')
              else f'<b>crossing toward {H["toward"]}</b>.') +
             ' The path is data. Extending it is not.</div>'
             '<div style="height:340px"><canvas id="quadChart"></canvas></div>'
            )(M.get('heading'), M.get('trail'))
          + '</div>')
    else:
        macro_box = f'<div class="box"><h2>Regime now</h2><div class="lede">unavailable: {M.get("note","")}</div></div>'

    tw  = sum(d['weight'] for d in DATA.values() if d.get('weight')) or 1
    held = [(t, d) for t, d in DATA.items() if d.get('weight')]
    wsc = (sum(d['weight'] * assessments[t]['rating_score'] for t, d in held) / tw
           if held and all(assessments[t]['quality_rank_eligible'] for t, d in held) else None)
    cw  = sum(d['weight'] for d in DATA.values() if d.get('weight') and cover(d))
    wcv = (sum(d['weight']*cover(d)*100 for d in DATA.values() if d.get('weight') and cover(d))/cw) if cw else None
    wrk = sum(d['weight']*rank_of[t] for t, d in held if t in rank_of)/tw
    eqr = sum(rank_of[t] for t, d in held if t in rank_of)/len(pts) if pts else 0
    uns = [(t, d['weight']) for t, d in held if not assessments[t]['quality_rank_eligible']]
    unscored = sum(w for _, w in uns)
    unscored_names = ', '.join(f'{t} {w:.1f}%' for t, w in sorted(uns, key=lambda kv: -kv[1]))
    port_box = ('<div class="box" style="border-color:#1d5433;background:#0e1712">'
        '<h2>Your book as one line</h2>'
        '<div data-portfolio-review-status hidden></div><div data-portfolio-reviewed>'
        f'<div class="lede" style="margin-bottom:8px">{len(held)} positions &middot; weighted score '
        f'<b>{fmt(wsc,".2f")}</b> &middot; weighted cover <b>{("%.0f%%" % wcv) if wcv else "n/a"}</b> &middot; '
        f'<b>weight-weighted rank {wrk:.1f}</b> against <b>{eqr:.1f}</b> if held equally.</div>'
        + (f'<div class="lede" style="margin-bottom:8px;color:#e5b45c"><b>{unscored:.1f}% of the '
           f'book lacks comparable reviewed scores</b><br>Holdings awaiting score review: {unscored_names}.</div>' if unscored else '')
        + ('<div class="lede" style="margin-bottom:8px">Every dot should sit on a line falling left to '
        'right: best ideas biggest. <b>Dots high and to the right are the problem</b> &mdash; size with no '
        'rank to justify it.</div>' if not unscored else '')
        + '<div style="height:280px"><canvas id="rwChart"></canvas></div></div></div>')

    fit_box = ('<div class="box"><h2>Best fit for the regime we are actually in</h2>'
               f'<div class="lede" style="margin-bottom:8px">Each row scored against <b>{cur_reg or "&mdash;"}</b>, '
               'not against the regime it happens to like best. This is what makes the regime column '
               'actionable rather than descriptive.</div>'
               '<div style="height:330px"><canvas id="fitChart"></canvas></div></div>') if cur_reg else ''

    if cur_reg:
        rb = regime_book(cur_reg, 30)
        rb_rows = ''.join(
            f'<tr><td class="rk">{i}</td><td class="tk">{t}</td><td class="se">{d.get("sector","")}</td>'
            f'<td class="mono"><b>{f:.1f}</b></td><td class="mono">{fmt(score(d),".2f")}</td>'
            f'<td class="mono">{fmt(None if cover(d) is None else cover(d)*100,".0f")}%</td>'
            f'<td class="mono">{valuation_read(d)}</td></tr>'
            for i, (t, d, f) in enumerate(rb, 1))
        regime_book_box = ('<div class="box"><h2>30-name regime book</h2>'
            f'<div class="lede">Ranked <b>only</b> by {cur_reg} fit. Score, risk, valuation and existing portfolio weight '
            'are shown only as diagnostics and never break a fit tie. Ticker alphabetically breaks exact ties.</div>'
            '<div class="tw"><table><thead><tr><th>#</th><th>Ticker</th><th>Sector</th><th>Fit</th>'
            '<th>Legacy total</th><th>NGV cover</th><th>Valuation</th></tr></thead><tbody>' + rb_rows + '</tbody></table></div></div>')
    else:
        regime_book_box = ''

    if SEC.get('rows'):
        rr = sorted(SEC['rows'].values(), key=lambda x: -(x.get('10y') if x.get('10y') is not None else -99))
        srows = ''
        for x in rr:
            eng = SECTOR_TO_ENGINE.get(x['sym'])
            aff = AFF['REFLATION'].get(eng) if eng else None
            ac = 'pos' if (aff or 0) > 0 else ('neg' if (aff or 0) < 0 else 'na')
            spy = x['sym'] == 'SPY'
            srows += ('<tr%s>' % (' style="background:#141826"' if spy else '')
                + f'<td class="tk">{x["sym"]}<div class="se">{x["name"]}</div></td>'
                + ''.join(f'<td class="pr {cls(x.get(w),8,0)}">'
                          f'{("%+.1f%%" % x[w]) if x.get(w) is not None else "&mdash;"}</td>'
                          for w in ('1y','3y','5y','10y'))
                + f'<td class="pr {ac}">{("%+d" % aff) if aff is not None else "&mdash;"}</td></tr>')
        sec_box = ('<div class="box"><h2>Eleven sectors, ten years</h2>'
          '<div class="lede" style="margin-bottom:10px">Annualised total return. The right-hand '
          'column is the same sector&rsquo;s <b>reflation affinity</b> from the engine&rsquo;s own '
          'table. <b>Read them together</b>: a decade where technology compounds and energy does '
          'not is a decade of falling discount rates, and a reflation tilt is a bet that the '
          'ordering inverts. Whether that is contrarian or late is the only question the table '
          'answers.</div>'
          '<div class="tw"><table><thead><tr><th>Sector</th><th>1y</th><th>3y</th><th>5y</th>'
          '<th>10y</th><th>Refl</th></tr></thead><tbody>' + srows + '</tbody></table></div>'
          '<div style="height:300px;margin-top:14px"><canvas id="secChart"></canvas></div></div>')
    else:
        sec_box = ''

    chart_box = ('<div class="box"><h2>Where the book sits on the growth / inflation grid</h2>'
                 '<div class="lede" style="margin-bottom:8px">Position-weighted, not a cross-sectional '
                 'average &mdash; averaging all 51 rows is dominated by the sector mix and barely moves. '
                 'Today: ' + pf_txt + '</div>'
                 '<div style="height:220px"><canvas id="regimeChart"></canvas></div>'
                 '<div id="chartNote" class="lede" style="font-size:12px;margin-top:6px"></div></div>')
    head = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>InvestorAce &middot; Master Scoreboard</title>'
            '<link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
            'family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap">'
            '<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>'
            '<style>' + CSS + DECISION_VIEW.CSS + DASHBOARD_VIEW.CSS + OPPORTUNITY_VIEW.CSS + CARD_OVERRIDE.CSS + SIGNAL_CHECKS.CSS + EARNINGS_VIEW.CSS + MARKET_PULSE.CSS + EARNINGS_VIEW.row_css(DATA) + '</style></head><body>')
    hdr = (f'<div class="kicker">InvestorAce &middot; Live &middot; {stamp}</div>'
           f'<h1>Master Scoreboard</h1>'
           f'<div class="lede">{len(DATA)} tickers &middot; <b>{withngv}</b> with NGV &middot; <b>{sum(1 for d in DATA.values() if epv(d) is not None)}</b> with EPV &middot; <b>{priced}</b> priced this run &middot; '
           f'<b>{na}</b> NGV-N/A. <b>NGV and EPV are separate valuation lenses.</b> The gap is diagnostic and is never fed into score or regime fit.</div>')
    issue_box = ''
    if issues:
        li = ''.join(f'<div class="mono">{escape(t)}: {escape(v)}</div>' for t,v in sorted(issues.items()))
        issue_box = f'<div class="box"><h2 style="color:#f06a6a">Price issues this run ({len(issues)})</h2>{li}</div>'
    adder = ('<div class="box"><h2>Add a ticker</h2>'
             '<div class="lede" style="margin-bottom:10px">Yahoo can supply the mechanical half &mdash; price, shares, '
             'cash flow, currency. It cannot supply subscores, the delivering metric or the clock classification. '
             'This opens a pre-filled GitHub issue; the workflow returns a tested draft PR for review. '
             'The ticker enters the report after that PR is reviewed and merged.</div>'
             '<input id="newTicker" placeholder="e.g. ASML.AS" style="width:220px">&nbsp;'
             '<button id="addTickerButton" type="button">Add via GitHub</button>&nbsp;'
             '<a id="gh" target="_blank" rel="noopener" style="display:none;background:#1d5433;color:#4ecb8a;border:1px solid #2a7a4a;border-radius:6px;padding:8px 14px;font-weight:700;text-decoration:none"></a>'
             '<textarea id="out" style="width:100%;height:150px;margin-top:10px" readonly></textarea></div>')
    tbl = (OPPORTUNITY_VIEW.guide(cur_reg) + '<div class="tw" tabindex="0" role="region" aria-label="Universe table"><table id="master-table"><thead><tr><th>#</th><th>Ticker</th><th>Business profile</th><th>Opportunity score</th><th>Legacy band</th><th>Risk</th>'
           '<th>Automatic signal</th><th>Cover</th><th>Cushion</th><th>Entry gap</th><th>Clock</th><th>Insider</th><th>Mom 12-1</th><th>Current regime fit</th>'
           '<th>NGV</th><th>EPV</th><th>EPV vs NGV</th><th>Entry@60%</th><th>Price</th><th>Fetched</th><th>Built</th></tr></thead><tbody>'
           + '\n'.join(rows) + '</tbody></table></div>')
    zin = ('<div style="margin-top:18px;text-align:right">'
           '<input id="zielIn" type="password" autocomplete="off" placeholder="&#8942;" '
           'style="width:96px;text-align:center;opacity:.55" aria-label="">'
           '&nbsp;<button id="zielBtn" type="button" '
           'style="padding:6px 11px;font-size:11px;opacity:.55">&#8594;</button></div>')

    foot = (f'<div class="foot">Snapshot written to history/. NGV capitalises the row FCF; EPV normalises operating earning power and subtracts net debt. '
            f'Neither valuation gap nor EPV confidence changes Score or Regime Fit. Regime model {REGIME_MODEL_VERSION}. '
            f'Cushion requires declared cash-flow growth; revenue and operating proxies are not comparable. '
            f'A cash-flow cushion below -0.5pp adds a penalty and a caution verdict. '
            f'Last pull {stamp}.<br>Not financial advice</div>')
    import base64
    ziel_payload = base64.b64encode((port_box + chart_box).encode('utf-8')).decode('ascii')
    js_z = ZIEL_JS.replace('__ZIELPAYLOAD__', ziel_payload)
    gate = '<div id="zielBox" data-open="0"></div>'
    # [FROM V2] atomic write. A build that dies mid-write used to leave
    # index.html truncated and the live site broken until the next cron run.
    proposal = portfolio_proposal(cur_reg, assessments=assessments) if cur_reg in REGIMES else None
    quality = data_quality()
    coverage_box = (f'<div class="box"><h2>Quote coverage: {quality["status"]}</h2>'
                    f'<p>{quality["quotes_available"]}/{quality["quotes_total"]} valid quotes; '
                    f'{len(quality["held_missing_quotes"])} held positions without a quote. '
                    'Rows without a valid quote show NO QUOTE and have no current action signal.</p>'
                    + ('<p>Held positions missing quotes: '
                       + escape(', '.join(quality['held_missing_quotes'])) + '</p>'
                       if quality['held_missing_quotes'] else '')
                    + ('<p>Manual discount-rate fallbacks: '
                       + escape('; '.join(f'{t}: {note}' for t, note in quality['wacc_fallbacks'].items()))
                       + '</p>' if quality['wacc_fallbacks'] else '') + '</div>'
                    + input_gap_box(quality['input_gaps']))
    explanations = {t: dict(score=score_components(d), regimes=regime_fit_components(d),
                            ngv=ngv(d), cover=cover(d), implied_growth=implied_growth(d),
                            cushion=cushion(d)) for t, d in DATA.items()}
    view_source = Path(__file__).with_name('assessment_view.js').read_text(encoding='utf-8')
    view_data = json.dumps(dict(assessments=assessments, opportunities=opportunities, holdings=[t for t, _ in held],
        actions={t: verdict(t, d, assessed=assessments[t])[0] for t, d in DATA.items()}),
        ensure_ascii=False, allow_nan=False).replace('<', '\\u003c').replace('&', '\\u0026')
    dashboard = DASHBOARD_VIEW.render(hdr, tbl, alert=EARNINGS_VIEW.alert(DATA, opportunities),
        stats=[('Companies', len(DATA)), ('Recorded quotes', f'{priced} / {len(DATA)}'),
               ('NGV available', withngv), ('EPV available', sum(epv(d) is not None for d in DATA.values()))],
        sections=[
            # 1 Dec 2026 (user's request): the long earnings list moved to its own page, the valuation map took its place.
            ('valuation-section', 'Valuation map', 'Forward P/E against expected revenue growth; earnings calendar on its own page',
             VALUATION_MAP.home_box()
             + '<p><a href="earnings-calendar.html">Earnings calendar: every reporting date of the next 90 days ↗</a></p>'
             + '<template id="earnings-calendar-page">' + EARNINGS_VIEW.panel(DATA, opportunities) + '</template>', True),
            ('market-context', 'Market & regime', 'Macro context, sector returns and regime rankings',
             MARKET_PULSE.thermometer((macro or {}).get('pulse')) + macro_box + fit_box + regime_book_box + sec_box),
            ('company-research', 'Analysis & research', 'Sources, score explanations and timing observations',
             OPPORTUNITY_VIEW.panel(opportunities) + SOURCE_REVIEW.panel(DATA, reviews) + DECISION_VIEW.panel(DATA, explanations, cur_reg)),
            ('portfolio-section', 'Portfolio', 'Existing portfolio access and historical charts', gate + zin),
            ('model-controls', 'Data & model', 'Coverage, open reviews, methodology and model checks',
             coverage_box + assessment_panel(assessments) + filing_monitoring_box(monitoring)
             + framework_panel(DATA, W, M, proposal) + fw_box + issue_box + adder)])
    html = (head + MARKET_PULSE.strip((macro or {}).get('pulse')) + dashboard + foot
            + '<script id="assessment-data" type="application/json">' + view_data + '</script>'
            + '<script>' + view_source + '\nInvestorAceAssessment.bindReport(JSON.parse(document.getElementById("assessment-data").textContent));</script>'
            + '<script>' + js + js_z + DASHBOARD_VIEW.JS + '</script></body></html>')
    html = i18n.localize(html, 'en')
    if write:
        atomic_text('index.html', html)
    return html

if __name__ == '__main__':
    published = run_build()
    bad = {t: d['price_note'] for t,d in DATA.items() if d.get('price_note')}
    print(f'{len(DATA)} tickers; quote coverage {data_quality()["status"]}; '
          f'committed build {published["run_id"]}; report {published["report_path"]}')
    if bad: print('PRICE ISSUES:', json.dumps(bad, indent=1), file=sys.stderr)
    gaps = data_quality()['input_gaps']
    if gaps:
        print('INPUT GAPS (issuer check needed):', '; '.join(
            f"{t} {g['window']} {','.join(g['conflicts']) or 'current window open'}"
            + ('' if g['issuer_bridge_current'] else f" (issuer bridge: {', '.join(g['issuer_bridge_windows']) or 'none'})")
            for t, g in sorted(gaps.items())))
