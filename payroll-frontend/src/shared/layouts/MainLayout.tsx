import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import {
  Box,
  Drawer,
  AppBar,
  Toolbar,
  Typography,
  ListItemIcon,
  IconButton,
  Avatar,
  Divider,
  alpha,
  Chip,
  Menu,
} from '@mui/material'
import {
  Menu as MenuIcon,
  Logout as LogoutIcon,
  Brightness4 as MoonIcon,
  Brightness7 as SunIcon,
  Business as BusinessIcon,
} from '@mui/icons-material'
import { CustomMenuItem } from 'src/shared/components/menu'
import { useThemeContext } from 'src/shared/contexts/ThemeContext'
import { useAuth } from 'src/features/auth/context/AuthContext'
import { SidebarContent } from 'src/shared/components/sidebar/SidebarContent'
import { useTheme } from '@mui/material/styles'

const DRAWER_WIDTH = 260
const VIEW_PORT_WIDTH = 95

const MainLayout = () => {
  const { toggleTheme, mode } = useThemeContext()
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(true)
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null)

  const handleLogout = async () => {
    await logout()
  }

  const theme = useTheme()

  const getRoleColor = (role: string) => {
    switch (role) {
      case 'SUPER_ADMIN':
        return 'error'
      case 'CUSTOMER_ADMIN':
        return 'primary'
      case 'PROVIDER':
        return 'success'
      default:
        return 'default'
    }
  }

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <AppBar
        position="fixed"
        elevation={0}
        sx={{
          zIndex: (theme) => theme.zIndex.drawer + 1,
          bgcolor: 'background.paper',
          color: 'text.primary',
          borderBottom: 1,
          borderColor: 'divider',
        }}
      >
        <Toolbar>
          <IconButton
            color="inherit"
            aria-label="toggle drawer"
            edge="start"
            onClick={() => setOpen(!open)}
            sx={{ mr: 2 }}
          >
            <MenuIcon />
          </IconButton>

          <Box sx={{ flexGrow: 1 }} />

          <IconButton
            aria-label={
              mode === 'dark' ? 'Ativar tema claro' : 'Ativar tema escuro'
            }
            onClick={toggleTheme}
            color="inherit"
            sx={{ mr: 2 }}
          >
            {mode === 'dark' ? <SunIcon /> : <MoonIcon />}
          </IconButton>

          {/* User Info Menu */}
          {user && (
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
              {/*
                Era um <Box onClick>: uma div clicável, invisível para o
                teclado (sem foco, sem Enter/Espaço) e anunciada sem papel
                nem nome por leitores de tela. O jsx-a11y não detecta porque
                não reconhece o Box do MUI como elemento do DOM.

                `component="button"` mantém o layout e devolve o
                comportamento nativo de botão.
              */}
              <Box
                component="button"
                type="button"
                onClick={(e) => setAnchorEl(e.currentTarget)}
                aria-label={`Conta de ${user.first_name || user.username}`}
                aria-haspopup="menu"
                aria-controls={anchorEl ? 'account-menu' : undefined}
                aria-expanded={Boolean(anchorEl)}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 2,
                  cursor: 'pointer',
                  p: 0.5,
                  borderRadius: 1,
                  // Zera o estilo nativo do <button> para preservar a aparência.
                  border: 'none',
                  background: 'none',
                  font: 'inherit',
                  color: 'inherit',
                  textAlign: 'inherit',
                  '&:hover': {
                    bgcolor: 'action.hover',
                  },
                  '&:focus-visible': {
                    outline: (t) => `2px solid ${t.palette.primary.main}`,
                    outlineOffset: 2,
                  },
                }}
              >
                <Box
                  sx={{
                    textAlign: 'right',
                    display: { xs: 'none', md: 'block' },
                  }}
                >
                  <Typography variant="subtitle2" fontWeight={600}>
                    {user.first_name || user.username}
                  </Typography>
                  <Box
                    sx={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 0.5,
                      justifyContent: 'flex-end',
                    }}
                  >
                    {user.company_name && (
                      <>
                        <BusinessIcon sx={{ fontSize: 14 }} />
                        <Typography variant="caption" color="text.secondary">
                          {user.company_name}
                        </Typography>
                      </>
                    )}
                  </Box>
                </Box>
                <Box
                  sx={{
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    gap: 0.5,
                  }}
                >
                  <Avatar
                    sx={{ width: 36, height: 36, bgcolor: 'primary.main' }}
                  >
                    {(user.first_name || user.username)[0].toUpperCase()}
                  </Avatar>
                  <Chip
                    label={user.role_display}
                    size="small"
                    color={getRoleColor(user.role)}
                    sx={{ height: 18, fontSize: '0.65rem' }}
                  />
                </Box>
              </Box>

              <Menu
                anchorEl={anchorEl} // Uses the new state
                id="account-menu"
                open={Boolean(anchorEl)}
                onClose={() => setAnchorEl(null)}
                onClick={() => setAnchorEl(null)}
                slotProps={{
                  paper: {
                    elevation: 0,
                    sx: {
                      overflow: 'visible',
                      filter: `drop-shadow(0px 2px 8px ${theme.palette.mode === 'dark' ? alpha(theme.palette.common.black, 0.8) : alpha(theme.palette.common.black, 0.32)})`,
                      mt: 1.5,
                      minWidth: 200,
                      '&:before': {
                        content: '""',
                        display: 'block',
                        position: 'absolute',
                        top: 0,
                        right: 14,
                        width: 10,
                        height: 10,
                        bgcolor: 'background.paper',
                        transform: 'translateY(-50%) rotate(45deg)',
                        zIndex: 0,
                      },
                    },
                  },
                }}
                transformOrigin={{ horizontal: 'right', vertical: 'top' }}
                anchorOrigin={{ horizontal: 'right', vertical: 'bottom' }}
              >
                <Box sx={{ px: 2, py: 1.5 }}>
                  <Typography variant="subtitle1" fontWeight={600}>
                    {user.first_name} {user.last_name}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    {user.email}
                  </Typography>
                </Box>
                <Divider />
                {user.company_name && (
                  <CustomMenuItem sx={{ py: 1.5 }}>
                    <ListItemIcon>
                      <BusinessIcon fontSize="small" />
                    </ListItemIcon>
                    <Box>
                      <Typography variant="body2" fontWeight={500}>
                        {user.company_name}
                      </Typography>
                      {user.company_cnpj && (
                        <Typography variant="caption" color="text.secondary">
                          CNPJ: {user.company_cnpj}
                        </Typography>
                      )}
                    </Box>
                  </CustomMenuItem>
                )}
                <Divider />
                <CustomMenuItem
                  onClick={handleLogout}
                  sx={{ color: 'error.main' }}
                >
                  <ListItemIcon>
                    <LogoutIcon fontSize="small" color="error" />
                  </ListItemIcon>
                  Sair
                </CustomMenuItem>
              </Menu>
            </Box>
          )}
        </Toolbar>
      </AppBar>

      <Drawer
        variant="persistent"
        open={open}
        sx={{
          width: DRAWER_WIDTH,
          flexShrink: 0,
          '& .MuiDrawer-paper': {
            width: DRAWER_WIDTH,
            boxSizing: 'border-box',
            borderShadow: (theme) => `1px solid ${theme.palette.divider}`,
          },
        }}
      >
        <SidebarContent />
      </Drawer>

      <Box
        component="main"
        sx={(theme) => ({
          flexGrow: 1,
          p: 3,
          minHeight: '100vh',
          minWidth: open
            ? `calc(${VIEW_PORT_WIDTH}vw - ${DRAWER_WIDTH}px)`
            : `${VIEW_PORT_WIDTH}vw`,
          bgcolor: 'background.default',

          marginLeft: open ? 0 : `${-DRAWER_WIDTH}px`,

          transition: theme.transitions.create('margin', {
            easing: open
              ? theme.transitions.easing.easeOut
              : theme.transitions.easing.sharp,
            duration: open
              ? theme.transitions.duration.enteringScreen
              : theme.transitions.duration.leavingScreen,
          }),
        })}
      >
        <Toolbar /> {/* Spacer for AppBar */}
        <Outlet />
      </Box>
    </Box>
  )
}

export default MainLayout
