import { useState } from 'react'
import {
  Card,
  CardContent,
  Button,
  Box,
  Chip,
  Typography,
  Collapse,
  IconButton,
  InputAdornment,
  Select,
  FormControl,
  InputLabel,
  Autocomplete,
  TextField,
} from '@mui/material'
import type { SelectChangeEvent } from '@mui/material'
import { DatePicker } from '@mui/x-date-pickers/DatePicker'
import { LocalizationProvider } from '@mui/x-date-pickers/LocalizationProvider'
import { AdapterDayjs } from '@mui/x-date-pickers/AdapterDayjs'
import dayjs, { Dayjs } from 'dayjs'
import 'dayjs/locale/pt-br'
import {
  FilterList,
  ExpandMore,
  ExpandLess,
  Clear,
  Search,
} from '@mui/icons-material'
import type { Provider } from 'src/shared/types'
import { CustomMenuItem } from 'src/shared/components/menu/CustomMenuItem'
import { useI18n } from 'src/i18n'

export interface PayrollFilters {
  status: string
  reference_month: string
  provider?: number
}

interface PayrollFiltersComponentProps {
  filters: PayrollFilters
  onFiltersChange: (filters: PayrollFilters) => void
  providers?: Provider[]
}

export const PayrollFiltersComponent = ({
  filters,
  onFiltersChange,
  providers = [],
}: PayrollFiltersComponentProps) => {
  const { t, locale } = useI18n()
  const [expanded, setExpanded] = useState(true)

  // Initialize local state once from props - no need to sync via useEffect
  // The "Apply Filters" button pattern means local state is independent until applied
  const [localFilters, setLocalFilters] = useState<PayrollFilters>(
    () => filters
  )

  // Local state for draft filters
  const [selectedMonth, setSelectedMonth] = useState<Dayjs | null>(() => {
    if (filters.reference_month) {
      const [month, year] = filters.reference_month.split('/')
      return dayjs(`${year}-${month}-01`)
    }
    return null
  })

  const handleApplyFilters = () => {
    onFiltersChange(localFilters)
  }

  const handleClearFilters = () => {
    const clearedFilters = {
      status: 'all',
      reference_month: '',
      provider: undefined,
    }
    setLocalFilters(clearedFilters)
    setSelectedMonth(null)
    onFiltersChange(clearedFilters)
  }

  const handleStatusChange = (event: SelectChangeEvent) => {
    setLocalFilters({ ...localFilters, status: event.target.value })
  }

  const handleMonthChange = (value: Dayjs | null) => {
    setSelectedMonth(value)
    if (value) {
      const formattedMonth = value.format('MM/YYYY')
      setLocalFilters({ ...localFilters, reference_month: formattedMonth })
    } else {
      setLocalFilters({ ...localFilters, reference_month: '' })
    }
  }

  const handleProviderChange = (newValue: Provider | null) => {
    setLocalFilters({
      ...localFilters,
      provider: newValue?.id || undefined,
    })
  }

  // Count how many filters are active (using localFilters)
  const activeFiltersCount =
    (localFilters.status !== 'all' ? 1 : 0) +
    (localFilters.reference_month ? 1 : 0) +
    (localFilters.provider ? 1 : 0)

  // Check if filters have changed
  const hasChanges =
    localFilters.status !== filters.status ||
    localFilters.reference_month !== filters.reference_month ||
    localFilters.provider !== filters.provider

  return (
    <Card
      elevation={2}
      sx={{
        borderRadius: 2,
        border: '1px solid',
        borderColor: 'divider',
        overflow: 'hidden',
        mb: 4,
      }}
    >
      <CardContent sx={{ p: 2, '&:last-child': { pb: 2 } }}>
        {/* Header */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            mb: expanded ? 2 : 0,
          }}
        >
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <FilterList color="primary" />
            <Typography variant="h6" sx={{ fontWeight: 600 }}>
              {t('payroll.filters.title')}
            </Typography>
          </Box>

          <Box sx={{ display: 'flex', gap: 1 }}>
            {activeFiltersCount > 0 && (
              <Button
                size="small"
                variant="outlined"
                startIcon={<Clear />}
                onClick={handleClearFilters}
                sx={{ textTransform: 'none' }}
              >
                {t('payroll.filters.clear')}
              </Button>
            )}
            <IconButton
              size="small"
              aria-label={
                expanded
                  ? t('payroll.filters.collapseAria')
                  : t('payroll.filters.expandAria')
              }
              aria-expanded={expanded}
              onClick={() => setExpanded(!expanded)}
              sx={{
                transform: expanded ? 'rotate(0deg)' : 'rotate(180deg)',
                transition: 'transform 0.3s',
              }}
            >
              {expanded ? <ExpandLess /> : <ExpandMore />}
            </IconButton>
          </Box>
        </Box>

        {/* Filters */}
        <Collapse in={expanded}>
          <Box
            sx={{
              display: 'grid',
              gridTemplateColumns: {
                xs: '1fr',
                sm: 'repeat(2, 1fr)',
                md: 'repeat(4, 1fr)',
              },
              gap: 2,
            }}
          >
            {/* Status */}
            <FormControl fullWidth size="small">
              <InputLabel>{t('common.status')}</InputLabel>
              <Select
                value={localFilters.status}
                label={t('common.status')}
                onChange={handleStatusChange}
              >
                <CustomMenuItem value="all">
                  <em>{t('payroll.filters.allStatuses')}</em>
                </CustomMenuItem>
                <CustomMenuItem value="DRAFT">
                  <Chip
                    size="small"
                    label={t('status.DRAFT')}
                    color="warning"
                    variant="filled"
                    sx={{ mr: 1 }}
                  />
                  {t('status.DRAFT')}
                </CustomMenuItem>
                <CustomMenuItem value="CLOSED">
                  <Chip
                    size="small"
                    label={t('status.CLOSED')}
                    color="info"
                    variant="filled"
                    sx={{ mr: 1 }}
                  />
                  {t('status.CLOSED')}
                </CustomMenuItem>
                <CustomMenuItem value="PAID">
                  <Chip
                    size="small"
                    label={t('status.PAID')}
                    color="success"
                    variant="filled"
                    sx={{ mr: 1 }}
                  />
                  {t('status.PAID')}
                </CustomMenuItem>
              </Select>
            </FormControl>

            {/* Reference Month */}
            <LocalizationProvider
              dateAdapter={AdapterDayjs}
              adapterLocale={locale === 'en' ? 'en' : 'pt-br'}
            >
              <DatePicker
                label={t('payroll.referenceMonth')}
                views={['month', 'year']}
                value={selectedMonth}
                onChange={handleMonthChange}
                slotProps={{
                  textField: {
                    size: 'small',
                    fullWidth: true,
                    InputProps: {
                      endAdornment: selectedMonth && (
                        <InputAdornment position="end">
                          <IconButton
                            size="small"
                            edge="end"
                            aria-label={t('payroll.filters.clearMonth')}
                            onClick={() => {
                              setSelectedMonth(null)
                              setLocalFilters({
                                ...localFilters,
                                reference_month: '',
                              })
                            }}
                          >
                            <Clear fontSize="small" />
                          </IconButton>
                        </InputAdornment>
                      ),
                    },
                  },
                }}
              />
            </LocalizationProvider>

            {/* Provider */}
            <Autocomplete
              options={providers || []}
              getOptionLabel={(option) => `${option.name} - ${option.role}`}
              value={
                providers?.find((p) => p.id === localFilters.provider) || null
              }
              onChange={(_, newValue) => handleProviderChange(newValue)}
              renderInput={(params) => (
                <TextField
                  {...params}
                  label={t('payroll.filters.providerLabel')}
                  size="small"
                  placeholder={t('payroll.filters.searchProvider')}
                  // Autocomplete still passes `params.InputProps`; the documented
                  // migration path is forwarding it inside slotProps.input.
                  slotProps={{
                    input: {
                      ...params.InputProps,
                      startAdornment: (
                        <>
                          <InputAdornment position="start">
                            <Search fontSize="small" color="action" />
                          </InputAdornment>
                          {params.InputProps.startAdornment}
                        </>
                      ),
                    },
                  }}
                />
              )}
              noOptionsText={t('payroll.filters.noProviders')}
              loadingText={t('common.loading')}
              isOptionEqualToValue={(option, value) => option.id === value.id}
            />

            {/* Apply Filters Button */}
            <Box
              sx={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'flex-end',
                gap: 1,
              }}
            >
              {hasChanges && (
                <Typography
                  variant="caption"
                  color="warning.main"
                  sx={{ display: { xs: 'none', md: 'block' } }}
                >
                  {t('payroll.filters.unappliedChanges')}
                </Typography>
              )}
              <Button
                variant="contained"
                size="small"
                onClick={handleApplyFilters}
                disabled={!hasChanges}
                sx={{
                  textTransform: 'none',
                  minWidth: 120,
                }}
              >
                {t('payroll.filters.apply')}
              </Button>
            </Box>
          </Box>
        </Collapse>
      </CardContent>
    </Card>
  )
}
