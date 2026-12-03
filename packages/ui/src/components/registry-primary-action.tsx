import type { ComponentPropsWithoutRef } from 'react';
import { cn } from '../lib/cn';

type Props =
  | ({ as: 'a' } & ComponentPropsWithoutRef<'a'>)
  | ({ as?: 'button' } & ComponentPropsWithoutRef<'button'>);

/** One primary treatment for opening or installing a registry listing. */
export function RegistryPrimaryAction(props: Props) {
  if (props.as === 'a') {
    const { as: _as, className, ...linkProps } = props;
    return <a {...linkProps} className={cn('mod-primary-action', className)} />;
  }
  const { as: _as, className, ...buttonProps } = props;
  return <button type="button" {...buttonProps} className={cn('mod-primary-action', className)} />;
}
