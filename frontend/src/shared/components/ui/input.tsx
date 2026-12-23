import * as React from 'react'
import { toAsciiDigits } from '@/shared/i18n/format'
import { cn } from '@/shared/utils/cn'

const NUMBER_MODES = new Set(['numeric', 'decimal', 'tel'])

function Input({
  className,
  type,
  onChange,
  onBeforeInput,
  ...props
}: React.ComponentProps<'input'>) {
  // a number field drops Bangla digits before there is any value to convert: type the ASCII
  // digit in their place (B-049)
  const beforeInput = (e: React.InputEvent<HTMLInputElement>) => {
    onBeforeInput?.(e)
    if (type !== 'number' || !e.data) return
    const ascii = toAsciiDigits(e.data)
    if (ascii === e.data) return
    e.preventDefault()
    document.execCommand('insertText', false, ascii)
  }
  // A Bangla keyboard types Bangla digits, which Number() and the server do not read (B-032)
  const change = (e: React.ChangeEvent<HTMLInputElement>) => {
    const field = e.target
    const ascii = toAsciiDigits(field.value)
    if (NUMBER_MODES.has(props.inputMode ?? '') && ascii !== field.value) {
      const at = field.selectionStart
      field.value = ascii
      field.setSelectionRange(at, at)
    }
    onChange?.(e)
  }
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        'h-9 w-full min-w-0 rounded-md border border-input bg-transparent px-3 py-1 text-base shadow-xs transition-[color,box-shadow] outline-none selection:bg-primary selection:text-primary-foreground file:inline-flex file:h-7 file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-foreground placeholder:text-muted-foreground disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50 md:text-sm dark:bg-input/30',
        'focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50',
        'aria-invalid:border-destructive aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40',
        className,
      )}
      {...props}
      onChange={change}
      onBeforeInput={beforeInput}
    />
  )
}

export { Input }
