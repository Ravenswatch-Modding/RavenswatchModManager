import type { ComponentPropsWithoutRef } from 'react';
import { cn } from '../lib/cn';

type Props = (
  | ({ as: 'a' } & ComponentPropsWithoutRef<'a'>)
  | ({ as?: 'button' } & ComponentPropsWithoutRef<'button'>)
) & { variant?: 'primary' | 'secondary' };

/** A stable action slot for opening, installing, or managing a registry listing. */
export function RegistryPrimaryAction(props: Props) {
  if (props.as === 'a') {
    const { as: _as, className, variant = 'primary', ...linkProps } = props;
    return (
      <a {...linkProps} data-variant={variant} className={cn('mod-primary-action', className)} />
    );
  }
  const { as: _as, className, variant = 'primary', ...buttonProps } = props;
  return (
    <button
      type="button"
      {...buttonProps}
      data-variant={variant}
      className={cn('mod-primary-action', className)}
    />
  );
}
