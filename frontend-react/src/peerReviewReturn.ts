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
  const destinationQuery = new URLSearchParams({ issuer, filing, view: 'provenance_ledger', review: 'peer' });
  const [cutoff] = query.getAll('decision_date');
  if (query.getAll('decision_date').length === 1 && cutoff && /^\d{4}-\d{2}-\d{2}$/.test(cutoff)) {
    const instant = new Date(cutoff);
    if (Number.isFinite(instant.getTime()) && instant.toISOString().startsWith(cutoff + 'T')) {
      destinationQuery.set('decision_date', cutoff);
    }
  }
  return '/pre-ipo/?' + destinationQuery;
}
