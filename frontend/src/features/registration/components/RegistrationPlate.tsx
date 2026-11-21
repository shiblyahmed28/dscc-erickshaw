import { useLang } from '@/shared/i18n/useLang'
import { cn } from '@/shared/utils/cn'

interface Props {
  plateBn: string
  plateEn: string
  /** Zone colour from the API; white letters on this colour (Schedule III). */
  colour: string
  qr?: string
  className?: string
}

/** The number plate as issued: white letters on the zone colour, with the QR when it is shown. */
export function RegistrationPlate({ plateBn, plateEn, colour, qr, className }: Props) {
  const lang = useLang()
  return (
    <div
      data-testid="plate"
      className={cn(
        'flex w-full max-w-md items-center justify-between gap-3 rounded-lg p-3 text-white',
        className,
      )}
      style={{ backgroundColor: colour }}
    >
      <div className="grid text-center leading-tight">
        <span className="text-lg font-bold">{lang === 'bn' ? plateBn : plateEn}</span>
        <span className="text-xs opacity-90" dir="ltr">
          {lang === 'bn' ? plateEn : plateBn}
        </span>
      </div>
      {qr ? (
        <img src={qr} alt="QR" className="size-20 rounded bg-white p-1" data-testid="plate-qr" />
      ) : null}
    </div>
  )
}
