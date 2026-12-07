import { useCallback, useState, type ReactElement } from 'react'
import ConfirmDialog, {
  type ConfirmDialogOptions,
} from 'src/shared/components/dialogs/ConfirmDialog'

interface PendingConfirm extends ConfirmDialogOptions {
  resolve: (confirmed: boolean) => void
}

/**
 * Promise-based replacement for the native window.confirm().
 *
 * Usage:
 *   const { confirm, confirmDialog } = useConfirmDialog()
 *   ...
 *   if (await confirm({ message: 'Remover?' })) mutation.mutate(id)
 *   ...
 *   return (<>{confirmDialog}{...}</>)
 */
export function useConfirmDialog() {
  const [pending, setPending] = useState<PendingConfirm | null>(null)

  const confirm = useCallback((options: ConfirmDialogOptions) => {
    return new Promise<boolean>((resolve) => {
      setPending({ ...options, resolve })
    })
  }, [])

  const close = useCallback((confirmed: boolean) => {
    setPending((current) => {
      current?.resolve(confirmed)
      return null
    })
  }, [])

  const confirmDialog: ReactElement = (
    <ConfirmDialog
      open={pending !== null}
      title={pending?.title}
      message={pending?.message}
      confirmLabel={pending?.confirmLabel}
      cancelLabel={pending?.cancelLabel}
      severity={pending?.severity}
      onConfirm={() => close(true)}
      onCancel={() => close(false)}
    />
  )

  return { confirm, confirmDialog }
}
