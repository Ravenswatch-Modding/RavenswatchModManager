/**
 * Contributions are closed. Installed desktop apps up to 6.2.2 still read this
 * to draw a funding bar and hide it on `null`.
 */
export function GET() {
  return Response.json(null, {
    headers: {
      'Access-Control-Allow-Origin': '*',
      'Cache-Control': 'public, max-age=300',
    },
  });
}
