import { z } from 'zod'

const required = z.string().trim().min(1, 'required')

export const userSchema = z.object({
  email: z.string().trim().min(1, 'required').pipe(z.email('email')),
  full_name_bn: required.max(150),
  full_name_en: z.string().max(150),
  phone: z.string().max(20),
  job_role: z.string().max(100),
  designation_bn: z.string().max(150),
  designation_en: z.string().max(150),
  posting_office_id: z.string(),
  password_mode: z.enum(['temporary', 'email_link']),
  temporary_password: z.string().max(128),
})
export type UserFormValues = z.infer<typeof userSchema>

export const BLANK: UserFormValues = {
  email: '',
  full_name_bn: '',
  full_name_en: '',
  phone: '',
  job_role: '',
  designation_bn: '',
  designation_en: '',
  posting_office_id: '',
  password_mode: 'temporary',
  temporary_password: '',
}
