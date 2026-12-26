import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useAccess } from './useAccess'

/** Which page a record opens on, and the permissions of that page (as in the officer routes). */
const NEEDS: Record<string, string[]> = {
  vehicles: ['page.vehicles'],
  owners: ['page.owners'],
  drivers: ['page.drivers'],
  applications: ['page.applications', 'application.view'],
  persons: ['page.owners', 'page.drivers'],
  appeals: ['appeal.decide'],
  zones: ['page.zone_dashboard'],
}

/**
 * A link from one page to a record of another module. Someone who may see this page but not that
 * one reads the same words as plain text, not a link that ends on "403" (B-144).
 */
export function RecordLink({
  to,
  className,
  dir,
  children,
}: {
  /** Also an address the server sent; one of another kind stays a link. */
  to: string
  className?: string
  dir?: 'ltr'
  children: ReactNode
}) {
  const access = useAccess()
  const needs = NEEDS[to.split('/')[1] ?? '']
  if (needs === undefined || access.hasAny(...needs))
    return (
      <Link to={to} className={className} dir={dir}>
        {children}
      </Link>
    )
  // neither the underline nor the area that makes a whole card clickable
  const plain = className
    ?.split(' ')
    .filter((c) => c !== 'underline' && !c.startsWith('after:'))
    .join(' ')
  return (
    <span className={plain} dir={dir}>
      {children}
    </span>
  )
}
