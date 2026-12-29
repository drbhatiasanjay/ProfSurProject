export function peerReviewReturnPath(search: string): string | null {
  const query = new URLSearchParams(search);
  const [destination] = query.getAll('return');
  const [issuer] = query.getAll('issuer');
  const [filing] = query.getAll('filing');
  if (query.getAll('return').length !== 1 || query.getAll('issuer').length !== 1 ||
      query.getAll('filing').length !== 1 || destination !== 'peer-review' ||
      !issuer || !/^[A-Z0-9_-]{1,40}$/.test(issuer) || !filing || !/^[a-f0-9]{64}$/.test(filing)) {
    return null;
  }
  return '/pre-ipo/?' + new URLSearchParams({ issuer, filing, view: 'provenance_ledger', review: 'peer' });
}
