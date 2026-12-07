import { annualHostingGoalCents, fundingSnapshot } from '../../../lib/funding';

export async function GET() {
  const snapshot = await fundingSnapshot();
  // This read-only total is public on the website and in the desktop WebView.
  return Response.json(snapshot && { ...snapshot, goalCents: annualHostingGoalCents }, {
    headers: {
      'Access-Control-Allow-Origin': '*',
      'Cache-Control': 'public, max-age=300',
    },
  });
}
