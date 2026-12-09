import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { createIntl, createIntlCache, IntlProvider } from 'react-intl'

import ptbrMessages from './ptbr.json'
import enMessages from './en.json'

export type SupportedLocale = 'pt-BR' | 'en'

const MESSAGES: Record<SupportedLocale, Record<string, string>> = {
  'pt-BR': ptbrMessages,
  en: enMessages,
}

const STORAGE_KEY = 'quitto_locale'
const cache = createIntlCache()

function getInitialLocale(): SupportedLocale {
  if (typeof window !== 'undefined') {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (saved === 'pt-BR' || saved === 'en') {
      return saved
    }
  }
  return 'pt-BR'
}

let activeIntl = createIntl(
  {
    locale: 'pt-BR',
    messages: MESSAGES['pt-BR'],
  },
  cache
)

/**
 * Translate a message key (such as `error.*` or `success.*` from the backend)
 * outside React components (e.g. in `apiError.ts` or services).
 * Returns the original string if it is not a registered translation key.
 */
export function translateMessage(
  keyOrMessage: string,
  values?: Record<string, string | number>
): string {
  const dict =
    MESSAGES[activeIntl.locale as SupportedLocale] ?? MESSAGES['pt-BR']
  if (keyOrMessage in dict) {
    return activeIntl.formatMessage({ id: keyOrMessage }, values)
  }
  return keyOrMessage
}

interface I18nContextValue {
  locale: SupportedLocale
  setLocale: (locale: SupportedLocale) => void
  t: (id: string, values?: Record<string, string | number>) => string
}

const I18nContext = createContext<I18nContextValue>({
  locale: 'pt-BR',
  setLocale: () => {},
  t: translateMessage,
})

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<SupportedLocale>(getInitialLocale)

  const setLocale = useCallback((next: SupportedLocale) => {
    setLocaleState(next)
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(STORAGE_KEY, next)
    }
  }, [])

  const intlInstance = useMemo(
    () =>
      createIntl(
        {
          locale,
          messages: MESSAGES[locale],
        },
        cache
      ),
    [locale]
  )

  useEffect(() => {
    activeIntl = intlInstance
  }, [intlInstance])

  const t = useCallback(
    (id: string, values?: Record<string, string | number>) =>
      intlInstance.formatMessage({ id, defaultMessage: id }, values),
    [intlInstance]
  )

  const value = useMemo(
    () => ({ locale, setLocale, t }),
    [locale, setLocale, t]
  )

  return (
    <I18nContext.Provider value={value}>
      <IntlProvider
        locale={locale}
        messages={MESSAGES[locale]}
        defaultLocale="pt-BR"
      >
        {children}
      </IntlProvider>
    </I18nContext.Provider>
  )
}

export function useI18n() {
  return useContext(I18nContext)
}
