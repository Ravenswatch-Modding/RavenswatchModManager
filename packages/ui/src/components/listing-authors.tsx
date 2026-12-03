'use client';

import type { createApiClient } from '@rsmm/api-client';
import { useQuery } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { UserAvatar } from './user-avatar';

type Author = { userId?: string | null; name: string };
type ProfileLoader = ReturnType<typeof createApiClient>['users']['profile'];
type ProfileLink = (id: string, name: string, className: string) => ReactNode;

/** Author attribution rendered as a row inside the listing metadata's definition list. */
export function ListingAuthors({
  label,
  authors,
  loadProfile,
  profileLink,
}: {
  label: string;
  authors: Author[];
  loadProfile: ProfileLoader;
  profileLink: ProfileLink;
}) {
  return (
    <div className="mod-authors">
      <dt>{label}</dt>
      <dd>
        <ul className="mod-author-list">
          {authors.map((author, index) => (
            <li key={author.userId ?? index}>
              <AuthorRow author={author} loadProfile={loadProfile} profileLink={profileLink} />
            </li>
          ))}
        </ul>
      </dd>
    </div>
  );
}

function AuthorRow({
  author,
  loadProfile,
  profileLink,
}: {
  author: Author;
  loadProfile: ProfileLoader;
  profileLink: ProfileLink;
}) {
  const { data } = useQuery({
    queryKey: ['users', 'profile', author.userId],
    queryFn: () => loadProfile(author.userId ?? ''),
    enabled: !!author.userId,
    staleTime: 5 * 60_000,
    retry: 1,
  });
  return (
    <div className="mod-author-card-person">
      <UserAvatar name={author.name} image={data?.user.image} className="h-6 w-6" />
      <div className="mod-author-card-identity">
        {author.userId ? (
          profileLink(author.userId, author.name, 'mod-author-card-name')
        ) : (
          <strong className="mod-author-card-name">{author.name}</strong>
        )}
        {data?.user.handle ? <span>@{data.user.handle}</span> : null}
      </div>
    </div>
  );
}
