'use client';
import { ModReport } from '@rsmm/ui';
import { api } from '../../lib/api';

export function ReportModal({ slug }: { slug: string }) {
  return <ModReport slug={slug} report={api.mods.report} />;
}
