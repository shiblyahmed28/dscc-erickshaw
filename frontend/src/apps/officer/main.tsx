import { mountApp } from '@/shared/mountApp'
import { withAuth } from '@/shared/auth/withAuth'
import { routes } from './routes'

mountApp('/officer', withAuth(routes), 'officer')
