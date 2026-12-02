import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Can } from '@/shared/auth/Can'
import { Button } from '@/shared/components/ui/button'
import type { SubjectType } from '../api/enforcementApi'

/** "File case" for whoever records violations (X4.1): on a profile it carries the subject, so a
 * scanned QR leads straight to the form; without one it opens the search. */
export function FileCaseButton({ subject, id }: { subject?: SubjectType; id?: string }) {
  const { t } = useTranslation('common')
  return (
    <Can perm="violation.record">
      <Button asChild className="min-h-11 print:hidden">
        <Link
          to={subject && id ? `/enforcement/new?subject=${subject}&id=${id}` : '/enforcement/new'}
        >
          {t('enforcement.file.button')}
        </Link>
      </Button>
    </Can>
  )
}
