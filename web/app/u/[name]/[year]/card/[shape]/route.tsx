import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { ImageResponse } from 'next/og';
import { SHAPES, ShareCard, type Shape } from '../../../../../../components/ShareCard';
import { getRecap, visitorAddress } from '../../../../../../lib/api';
import { isYear } from '../../../../../../lib/dates';

const asset = (name: string) => readFile(join(process.cwd(), 'assets', name));
const inline = (type: string, data: Buffer) => `data:image/${type};base64,${data.toString('base64')}`;

/** The picture to share, at /u/name/2026/card/tall or /wide. */
export async function GET(request: Request, { params }: RouteContext<'/u/[name]/[year]/card/[shape]'>) {
  const { name, year, shape } = await params;
  if (!Object.hasOwn(SHAPES, shape) || !isYear(year, new Date())) return new Response('Not found', { status: 404 });

  const result = await getRecap(name, year, visitorAddress(request.headers));
  if (!result.ok) return new Response('No picture right now', { status: result.problem === 'unknown' ? 404 : 503 });
  const { recap } = result;
  if (!recap.personality) return new Response('Nothing to share', { status: 404 });

  const [scene, mascot, sans, serif] = await Promise.all([
    asset(`share-${shape}.jpg`),
    asset(`${recap.personality.name}.png`),
    asset('InstrumentSans.ttf'),
    asset('YoungSerif.ttf'),
  ]);
  return new ImageResponse(
    <ShareCard recap={recap} shape={shape as Shape} scene={inline('jpeg', scene)} mascot={inline('png', mascot)} />,
    {
      ...SHAPES[shape as Shape],
      fonts: [
        { name: 'Instrument Sans', data: sans, weight: 500, style: 'normal' },
        { name: 'Young Serif', data: serif, weight: 400, style: 'normal' },
      ],
      headers: { 'Cache-Control': 'public, max-age=3600, s-maxage=3600' }, // a recap this year changes hourly
    },
  );
}
