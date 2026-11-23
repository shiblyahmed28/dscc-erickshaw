/** Structured address helpers (R1.3). One block = present, permanent or garage. */
export interface AddressValue {
  area: string | null
  area_other_text: string
  ward: string | null
  address_line: string
  is_outside_dscc: boolean
  outside_text: string
}

export const EMPTY_ADDRESS: AddressValue = {
  area: null,
  area_other_text: '',
  ward: null,
  address_line: '',
  is_outside_dscc: false,
  outside_text: '',
}

type Bag = Record<string, unknown>

/** Read one block out of an API object whose keys start with ``prefix_``. */
export function readAddress(src: Bag, prefix: string): AddressValue {
  const str = (k: string) =>
    typeof src[`${prefix}_${k}`] === 'string' ? (src[`${prefix}_${k}`] as string) : ''
  const id = (k: string) =>
    typeof src[`${prefix}_${k}`] === 'string' ? (src[`${prefix}_${k}`] as string) : null
  return {
    area: id('area'),
    area_other_text: str('area_other_text'),
    ward: id('ward'),
    address_line: str('address_line'),
    is_outside_dscc: src[`${prefix}_is_outside_dscc`] === true,
    outside_text: str('outside_text'),
  }
}

/** Write a block into request-body keys ``prefix_*`` (the outside fields only when allowed). */
export function writeAddress(prefix: string, v: AddressValue, withOutside: boolean): Bag {
  const out: Bag = {
    [`${prefix}_area`]: v.is_outside_dscc ? null : v.area,
    [`${prefix}_area_other_text`]: v.is_outside_dscc ? '' : v.area_other_text,
    [`${prefix}_ward`]: v.is_outside_dscc ? null : v.ward,
    [`${prefix}_address_line`]: v.address_line,
  }
  if (withOutside) {
    out[`${prefix}_is_outside_dscc`] = v.is_outside_dscc
    out[`${prefix}_outside_text`] = v.is_outside_dscc ? v.outside_text : ''
  }
  return out
}

export const sameAddress = (a: AddressValue, b: AddressValue) =>
  JSON.stringify(a) === JSON.stringify(b)

/** What the form still needs before an address can be saved (empty list = fine). */
export function addressProblems(v: AddressValue, opts: { inside: boolean }): string[] {
  if (v.is_outside_dscc) return v.outside_text.trim() ? [] : ['outside']
  if (v.area) return []
  if (v.area_other_text.trim()) return v.ward ? [] : ['ward']
  return opts.inside ? ['area'] : []
}
