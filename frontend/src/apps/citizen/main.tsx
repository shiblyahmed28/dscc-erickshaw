import { mountApp } from '@/shared/mountApp'
import { routes } from './routes'

mountApp('/citizen', routes, 'citizen')
