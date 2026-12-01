import type { ModListItem } from '@rsmm/schemas';
import { CachedImage } from '@rsmm/ui';
import { Package } from 'lucide-react';
import Link from 'next/link';

export type FeaturedHeroMod = Pick<ModListItem, 'id' | 'imageUrl'> & {
  title: string;
  description: string;
};

/** One link, including the cards: the whole stack opens the registry. */
export function FeaturedModStack({ mods }: { mods: FeaturedHeroMod[] }) {
  return (
    <Link href="/registry" className="home-mod-stack" aria-label="Browse mods">
      {mods.length > 0 ? (
        <span className="home-mod-stack-cards" data-count={mods.length}>
          {mods.map((mod, index) => (
            <span className="home-mod-stack-card" data-position={index} key={mod.id}>
              <span className="home-mod-stack-surface">
                <span className="home-mod-stack-art">
                  <Package className="home-mod-stack-placeholder" size={40} aria-hidden />
                  {mod.imageUrl ? (
                    <CachedImage src={mod.imageUrl} alt="" thumb={640} width={640} height={360} />
                  ) : null}
                </span>
                <span className="home-mod-stack-card-copy">
                  <span className="home-mod-stack-name">{mod.title}</span>
                  <span className="home-mod-stack-description">{mod.description}</span>
                </span>
              </span>
            </span>
          ))}
        </span>
      ) : (
        <span className="home-mod-stack-empty">
          <Package size={48} aria-hidden />
          <span>Find your next mod</span>
          <span>Explore the community registry</span>
        </span>
      )}
    </Link>
  );
}
