import type { MenuGroup, MenuItem } from '@/apps/officer/menu'

/** May this user see the item? (UX only: the API enforces every permission.) */
export function itemVisible(
  item: MenuItem,
  has: (code: string) => boolean,
  organisationKind?: string,
  superAdmin = false,
): boolean {
  return (
    [item.permission].flat().some(has) &&
    (!item.alsoAny || item.alsoAny.some(has)) &&
    (!item.organisationKind || superAdmin || item.organisationKind === organisationKind) &&
    (!item.hiddenFor || superAdmin || item.hiddenFor !== organisationKind)
  )
}

/** Only the items the user may open; groups left empty disappear. */
export function visibleGroups(
  groups: MenuGroup[],
  has: (code: string) => boolean,
  organisationKind?: string,
  superAdmin = false,
): MenuGroup[] {
  return groups
    .map((g) => ({
      ...g,
      items: g.items.filter((i) => itemVisible(i, has, organisationKind, superAdmin)),
    }))
    .filter((g) => g.items.length > 0)
}
