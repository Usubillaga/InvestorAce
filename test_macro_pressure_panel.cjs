'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');
const {describe} = require('./macro-pressure-panel.js');
const now = Date.parse('2026-12-22T22:00:00Z');
const reading = {schema:'macro-pressure-v1',status:'ok',as_of:'2026-12-22',
  valid_until:'2026-12-28T21:30:00+00:00',state:'pressure',last_event:{kind:'pressure',date:'2026-12-22'}};
test('renders current observation and transition in three languages', () => {
  assert.match(describe(reading,'es',now), /Presión confirmada.*Fecha común: 2026-12-22/);
  assert.match(describe(reading,'en',now), /Pressure confirmed.*Last transition/);
  assert.match(describe(reading,'de',now), /Druck bestätigt.*Letzter Wechsel/);
});
test('unavailable, stale, malformed, or future payloads never show current pressure', () => {
  for (const value of [null,{...reading,status:'unavailable'},{...reading,last_event:null},
    {...reading,valid_until:'2026-12-22T20:00:00+00:00'},{...reading,as_of:'2026-12-23'},
    {...reading,as_of:'2026-02-31'},{...reading,state:'constructor'}]) {
    assert.match(describe(value,'es',now), /^Sin lectura confirmada disponible/);
  }
});
