import { NextResponse, type NextRequest } from 'next/server';
import { cancelToken } from '../../../lib/oauth';
import { SESSION, readSession } from '../../../lib/session';

export async function POST(request: NextRequest) {
  const session = readSession(request.cookies.get(SESSION)?.value);
  if (session) await cancelToken(session.token);
  const response = NextResponse.redirect(`${request.nextUrl.origin}/`, 303);
  response.cookies.delete(SESSION);
  return response;
}
