import { annualHostingGoalCents, fundingSnapshot } from '../../../lib/funding';

export async function GET(request: Request) {
  const refresh = new URL(request.url).searchParams.get('refresh') === '1';
  const snapshot = await fundingSnapshot(refresh);
  // This read-only total is public on the website and in the desktop WebView.
  return Response.json(snapshot && { ...snapshot, goalCents: annualHostingGoalCents }, {
    headers: {
      'Access-Control-Allow-Origin': '*',
      'Cache-Control': `public, max-age=${refresh ? 5 : 300}`,
    },
  });
}
