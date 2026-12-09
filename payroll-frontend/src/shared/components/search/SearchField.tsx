import { useEffect, useRef, useState } from 'react'
import { TextField, InputAdornment } from '@mui/material'
import { Search as SearchIcon } from '@mui/icons-material'

interface SearchFieldProps {
  /**
   * Valor inicial do campo. O componente é NÃO-CONTROLADO: mudanças
   * posteriores nesta prop são ignoradas de propósito, para que o campo nunca
   * sobrescreva o que o usuário está digitando.
   *
   * Antes a prop se chamava `value` e era sincronizada por um useEffect com
   * `// eslint-disable-next-line react-hooks/set-state-in-effect` — o
   * componente tentava ser controlado e não-controlado ao mesmo tempo, e a
   * supressão escondia essa ambiguidade (F-12). Se um dia for preciso um
   * campo de verdade controlado, o caminho é usar `<TextField>` direto.
   */
  defaultValue?: string
  onChange?: (value: string) => void
  /** Chamado após `debounceDelay` sem digitação. Não dispara no mount. */
  onSearch?: (value: string) => void
  placeholder?: string
  width?: string | number
  debounceDelay?: number
  /** Nome acessível do campo, lido por leitores de tela. */
  ariaLabel?: string
}

export function SearchField({
  defaultValue = '',
  onChange,
  onSearch,
  placeholder = 'Buscar...',
  width = '100%',
  debounceDelay = 500,
  ariaLabel = 'Buscar',
}: SearchFieldProps) {
  const [value, setValue] = useState(defaultValue)
  const isFirstRender = useRef(true)

  // `onSearch` fica num ref para ficar fora das dependências do efeito: se o
  // pai passar uma função inline (o caso comum), incluí-la nas deps reiniciava
  // o timer de debounce a cada render do pai.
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
      placeholder={placeholder}
      size="small"
      sx={{ width }}
      slotProps={{
        input: {
          'aria-label': ariaLabel,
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
