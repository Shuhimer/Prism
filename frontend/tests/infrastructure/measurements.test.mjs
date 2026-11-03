import test from 'node:test';
import assert from 'node:assert/strict';
import {measurementsURL} from '../i18n-loader.mjs';
test('diagnostics reject nonfinite timings and keep only 200 bounded records',async()=>{
 const {recordMeasurement,readMeasurements}=await import(measurementsURL);
 recordMeasurement('bad',NaN);recordMeasurement('bad',-1);
 for(let i=0;i<240;i++)recordMeasurement('client_queue',i);
 const rows=readMeasurements();assert.equal(rows.length,200);assert.equal(rows[0].milliseconds,40);
 rows.pop();assert.equal(readMeasurements().length,200);
 assert.deepEqual(Object.keys(rows[0]),['phase','milliseconds','at']);
});
