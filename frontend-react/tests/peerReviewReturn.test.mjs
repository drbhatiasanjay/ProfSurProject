import assert from 'node:assert/strict';
import test from 'node:test';
import { peerReviewReturnPath } from '../src/peerReviewReturn.ts';

const digest = 'a'.repeat(64);
const valid = `?return=peer-review&issuer=SWIGGY&filing=${digest}`;

test('restores only the bound filing review on the same origin', () => {
  assert.equal(peerReviewReturnPath(valid + '&next=https://elsewhere.example'),
    `/pre-ipo/?issuer=SWIGGY&filing=${digest}&view=provenance_ledger&review=peer`);
});

test('ignores malformed or ambiguous review return selections', () => {
  for (const query of [
    '', '?return=https://elsewhere.example', valid + '&issuer=APPL_CONT',
    valid.replace('SWIGGY', '%2F%2Felsewhere.example'),
    valid.replace(digest, 'bad-digest'),
    valid.replace('peer-review', 'provenance_ledger'),
  ]) assert.equal(peerReviewReturnPath(query), null);
});
