import { useEffect, useRef, useState } from 'react'
import { TextField, InputAdornment } from '@mui/material'
import { Search as SearchIcon } from '@mui/icons-material'
import { useI18n } from 'src/i18n'

interface SearchFieldProps {
  /**
   * Initial field value. The component is UNCONTROLLED: subsequent changes to
   * this prop are intentionally ignored so the field never overwrites what
   * the user is typing.
   *
   * Previously this prop was named `value` and synced via a useEffect with
   * `// eslint-disable-next-line react-hooks/set-state-in-effect` — the
   * component tried to be both controlled and uncontrolled, and the suppression
   * hid that ambiguity (F-12). If a truly controlled field is ever needed,
   * use `<TextField>` directly.
   */
  defaultValue?: string
  onChange?: (value: string) => void
  /** Called after `debounceDelay` without typing. Does not fire on mount. */
  onSearch?: (value: string) => void
  placeholder?: string
  width?: string | number
  debounceDelay?: number
  /** Accessible name of the field, read by screen readers. */
  ariaLabel?: string
}

export function SearchField({
  defaultValue = '',
  onChange,
  onSearch,
  placeholder,
  width = '100%',
  debounceDelay = 500,
  ariaLabel,
}: SearchFieldProps) {
  const { t } = useI18n()
  const resolvedPlaceholder = placeholder ?? `${t('common.search')}...`
  const resolvedAriaLabel = ariaLabel ?? t('common.search')
  const [value, setValue] = useState(defaultValue)
  const isFirstRender = useRef(true)

  // Keep `onSearch` in a ref to exclude it from effect dependencies: if the
  // parent passes an inline function (common), including it in deps would reset
  // the debounce timer on every parent render.
  const onSearchRef = useRef(onSearch)
  useEffect(() => {
    onSearchRef.current = onSearch
  }, [onSearch])

  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false
      return
    }

    const handler = setTimeout(() => {
      onSearchRef.current?.(value)
    }, debounceDelay)

    return () => clearTimeout(handler)
  }, [value, debounceDelay])

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setValue(e.target.value)
    onChange?.(e.target.value)
  }

  return (
    <TextField
      value={value}
      onChange={handleChange}
      placeholder={resolvedPlaceholder}
      size="small"
      sx={{ width }}
      slotProps={{
        input: {
          'aria-label': resolvedAriaLabel,
          startAdornment: (
            <InputAdornment position="start">
              <SearchIcon color="action" />
            </InputAdornment>
          ),
        },
      }}
    />
  )
}
