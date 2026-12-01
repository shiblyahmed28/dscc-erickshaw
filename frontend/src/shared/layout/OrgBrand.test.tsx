import { act, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { QueryClientProvider } from '@tanstack/react-query'
import { I18nextProvider } from 'react-i18next'
import { createQueryClient } from '@/shared/api/queryClient'
import i18n from '@/shared/i18n'
import { headerDetails } from '@/shared/auth/headerDetails'
import type { Me } from '@/shared/auth/useMe'
import { Brand } from './Brand'

const mocks = vi.hoisted(() => ({ me: { data: undefined as unknown } }))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const org = (kind: string, bn: string, en: string) => ({
  id: 'o1',
  code: kind,
  kind,
  name_bn: bn,
  name_en: en,
  header_text_bn: '',
  header_text_en: '',
  logo_url: null,
})
const me = (organisation: unknown, extra: Partial<Me> = {}) =>
  ({
    id: 'u1',
    email: 'x@dscc.local',
    full_name_bn: 'নাম',
    full_name_en: 'Name',
    user_type: 'STAFF',
    permissions: [],
    scopes: {},
    all_scope_codes: [],
    is_super_admin: false,
    organisation,
    ...extra,
  }) as unknown as Me

beforeEach(async () => {
  mocks.me = { data: undefined }
  await act(async () => {
    await i18n.changeLanguage('bn')
  })
})

describe('Brand with the user organisation (W1.3)', () => {
  it('shows the DSCC name and, for police, the police logo and text beside it', () => {
    mocks.me = { data: me(org('POLICE', 'বাংলাদেশ পুলিশ (ট্রাফিক)', 'Bangladesh Police (Traffic)')) }
    render(
      <QueryClientProvider client={createQueryClient()}>
        <I18nextProvider i18n={i18n}>
          <Brand />
        </I18nextProvider>
      </QueryClientProvider>,
    )
    expect(screen.getByText('ঢাকা দক্ষিণ সিটি কর্পোরেশন')).toBeInTheDocument()
    const box = screen.getByTestId('org-brand')
    expect(box).toHaveTextContent('বাংলাদেশ পুলিশ (ট্রাফিক)')
    expect(box.querySelector('img')).not.toBeNull()
  })

  it('shows nothing extra for DSCC staff, citizens and before the data arrives', () => {
    for (const data of [
      me(org('DSCC', 'ডিএসসিসি', 'DSCC')),
      me(org('CITIZEN', 'নাগরিক', 'Citizens')),
      undefined,
    ]) {
      mocks.me = { data }
      const view = render(
        <QueryClientProvider client={createQueryClient()}>
          <I18nextProvider i18n={i18n}>
            <Brand />
          </I18nextProvider>
        </QueryClientProvider>,
      )
      expect(screen.queryByTestId('org-brand')).not.toBeInTheDocument()
      view.unmount()
    }
  })

  it('a manufacturer shows its name without a logo', () => {
    mocks.me = { data: me(org('MANUFACTURER', 'নমুনা মোটরস', 'Sample Motors')) }
    render(
      <QueryClientProvider client={createQueryClient()}>
        <I18nextProvider i18n={i18n}>
          <Brand />
        </I18nextProvider>
      </QueryClientProvider>,
    )
    const box = screen.getByTestId('org-brand')
    expect(box).toHaveTextContent('নমুনা মোটরস')
    expect(box.querySelector('img')).toBeNull()
  })
})

describe('headerDetails', () => {
  it('lists roles, rank, unit and organisation in the chosen language', () => {
    const user = me(org('POLICE', 'বাংলাদেশ পুলিশ (ট্রাফিক)', 'Bangladesh Police (Traffic)'), {
      roles: [{ code: 'police_inspector', name_bn: 'পুলিশ পরিদর্শক', name_en: 'Police inspector' }],
      rank_bn: 'ইন্সপেক্টর',
      rank_en: 'Inspector',
      unit: { type: 'OP_ZONE', name_bn: 'পূর্ব অঞ্চল', name_en: 'East zone' },
    })
    expect(headerDetails(user, 'en')).toEqual([
      'Police inspector',
      'Inspector',
      'East zone',
      'Bangladesh Police (Traffic)',
    ])
    expect(headerDetails(user, 'bn')[1]).toBe('ইন্সপেক্টর')
    expect(headerDetails(undefined, 'bn')).toEqual([])
    const plain = me(org('DSCC', 'ডিএসসিসি', 'DSCC'), { designation_en: 'Clerk' })
    expect(headerDetails(plain, 'en')).toEqual(['Clerk', 'DSCC'])
  })
})
