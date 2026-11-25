import { z } from 'zod'

/** Messages are i18n keys, translated when rendered. */
export const passwordRule = z
  .string()
  .min(12, 'auth:password.policy')
  .regex(/[a-z]/, 'auth:password.policy')
  .regex(/[A-Z]/, 'auth:password.policy')
  .regex(/\d/, 'auth:password.policy')
