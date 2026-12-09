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
  title = 'Confirmar ação',
  message = '',
  confirmLabel = 'Confirmar',
  cancelLabel = 'Cancelar',
  severity = 'warning',
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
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
          {title}
        </Box>
      </DialogTitle>
      <DialogContent>
        <DialogContentText>{message}</DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel}>{cancelLabel}</Button>
        <Button onClick={onConfirm} variant="contained" color={severity}>
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
