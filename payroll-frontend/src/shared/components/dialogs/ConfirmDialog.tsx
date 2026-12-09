import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogContentText,
  DialogActions,
  Button,
  Box,
} from '@mui/material'
import WarningIcon from '@mui/icons-material/Warning'
import { useI18n } from 'src/i18n'

export type ConfirmSeverity = 'warning' | 'error' | 'info'

export interface ConfirmDialogOptions {
  title?: string
  message: string
  confirmLabel?: string
  cancelLabel?: string
  severity?: ConfirmSeverity
}

interface ConfirmDialogProps extends Partial<ConfirmDialogOptions> {
  open: boolean
  onConfirm: () => void
  onCancel: () => void
}

/**
 * Presentational confirmation dialog. Drive it with useConfirmDialog, which
 * exposes a promise-based confirm() in place of the native window.confirm().
 */
export default function ConfirmDialog({
  open,
  title,
  message = '',
  confirmLabel,
  cancelLabel,
  severity = 'warning',
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const { t } = useI18n()
  const resolvedTitle = title ?? t('common.confirmAction')
  const resolvedConfirmLabel = confirmLabel ?? t('common.confirm')
  const resolvedCancelLabel = cancelLabel ?? t('common.cancel')

  return (
    <Dialog
      open={open}
      onClose={onCancel}
      maxWidth="xs"
      fullWidth
      aria-labelledby="confirm-dialog-title"
    >
      <DialogTitle id="confirm-dialog-title">
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <WarningIcon color={severity} />
          {resolvedTitle}
        </Box>
      </DialogTitle>
      <DialogContent>
        <DialogContentText>{message}</DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel}>{resolvedCancelLabel}</Button>
        <Button onClick={onConfirm} variant="contained" color={severity}>
          {resolvedConfirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
