# Stooq probe

Run 2026-12-11: 0 of 9 markets pass. **Stooq NOT usable from GitHub runners.**

| Yahoo | Stooq | Quote | History | Passes |
|---|---|---|---|---|
| ADBE | adbe.us | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |
| SAP.DE | sap.de | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |
| HSBA.L | hsba.uk | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |
| WKL.AS | wkl.nl | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |
| MC.PA | mc.fr | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |
| ITX.MC | itx.es | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |
| SHOP.TO | shop.ca | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |
| 1211.HK | 1211.hk | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |
| 7203.T | 7203.jp | HTTPError: HTTP Error 404: Not Found | no rows (<!DOCTYPE html><html><head><meta charset="utf-8"><meta name=) | no |

A market passes with a positive close at most 7 days old and at least 200 daily rows. Probe only; nothing in the model uses Stooq yet.
