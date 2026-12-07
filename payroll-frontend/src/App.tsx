import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { CssBaseline, ThemeProvider } from '@mui/material'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { SnackbarProvider } from 'notistack'
import { ThemeContextProvider } from 'src/shared/contexts/ThemeContext'
import { AuthProvider } from 'src/features/auth/context/AuthContext'
import { getTheme } from '@payroll/design-system'
import dayjs from 'dayjs'
import 'dayjs/locale/pt-br'

// Layouts & Pages
// Layouts & Pages
import MainLayout from 'src/shared/layouts/MainLayout'
import Dashboard from 'src/features/dashboard/pages/Dashboard'
import Providers from 'src/features/providers/pages/Providers'
import Payrolls from 'src/features/payroll/pages/Payrolls'
import Reports from 'src/features/reports/pages/Reports'
import Settings from 'src/features/settings/pages/Settings'
import LoginPage from 'src/features/auth/pages/LoginPage'
import RegisterPage from 'src/features/auth/pages/RegisterPage'
import ForgotPasswordPage from 'src/features/auth/pages/ForgotPasswordPage'
import ResetPasswordPage from 'src/features/auth/pages/ResetPasswordPage'
import UnauthorizedPage from 'src/shared/pages/UnauthorizedPage'
import SuperAdminOverview from 'src/features/admin/pages/Overview'
import SuperAdminCompanies from 'src/features/admin/pages/Companies'
import CompanyConfig from 'src/features/admin/pages/CompanyConfig'
import CompanySubscription from 'src/features/admin/pages/CompanySubscription'
import SuperAdminApprovals from 'src/features/admin/pages/Approvals'
import SuperAdminSubscriptions from 'src/features/admin/pages/Subscriptions'
import MathTemplateManager from 'src/features/admin/pages/MathTemplateManager'
import ProviderPayments from 'src/features/providers/pages/ProviderPayments'
import LandingPage from 'src/shared/pages/LandingPage'
import { ProtectedRoute } from 'src/shared/components/routing'

const EmployeeView = () => <div>Employee View (Coming Soon)</div>

const queryClient = new QueryClient()

// Configure dayjs to use Brazilian Portuguese locale globally
dayjs.locale('pt-br')

// Fixed light theme for login page
const loginTheme = getTheme('light')

function App() {
  return (
    <BrowserRouter>
      <SnackbarProvider
        maxSnack={3}
        anchorOrigin={{ vertical: 'top', horizontal: 'right' }}
      >
        <QueryClientProvider client={queryClient}>
          <AuthProvider>
            <Routes>
              {/* Landing page — public, uses dynamic theme */}
              <Route
                path="/landing"
                element={
                  <ThemeContextProvider>
                    <CssBaseline />
                    <LandingPage />
                  </ThemeContextProvider>
                }
              />

              {/* Public Routes - Auth pages with fixed light theme */}
              <Route
                path="/login"
                element={
                  <ThemeProvider theme={loginTheme}>
                    <CssBaseline />
                    <LoginPage />
                  </ThemeProvider>
                }
              />
              <Route
                path="/register"
                element={
                  <ThemeProvider theme={loginTheme}>
                    <CssBaseline />
                    <RegisterPage />
                  </ThemeProvider>
                }
              />
              <Route
                path="/forgot-password"
                element={
                  <ThemeProvider theme={loginTheme}>
                    <CssBaseline />
                    <ForgotPasswordPage />
                  </ThemeProvider>
                }
              />
              <Route
                path="/reset-password"
                element={
                  <ThemeProvider theme={loginTheme}>
                    <CssBaseline />
                    <ResetPasswordPage />
                  </ThemeProvider>
                }
              />

              {/* All other routes with dynamic theme */}
              <Route
                path="/*"
                element={
                  <ThemeContextProvider>
                    <CssBaseline />
                    <Routes>
                      <Route
                        path="/unauthorized"
                        element={<UnauthorizedPage />}
                      />

                      {/* Super Admin Routes */}
                      <Route
                        path="/super-admin"
                        element={
                          <ProtectedRoute allowedRoles={['SUPER_ADMIN']}>
                            <MainLayout />
                          </ProtectedRoute>
                        }
                      >
                        <Route
                          index
                          element={<Navigate to="dashboard" replace />}
                        />
                        <Route
                          path="dashboard"
                          element={<SuperAdminOverview />}
                        />
                        <Route
                          path="companies"
                          element={<SuperAdminCompanies />}
                        />
                        <Route
                          path="companies/:id/config"
                          element={<CompanyConfig />}
                        />
                        <Route
                          path="companies/:id/subscription"
                          element={<CompanySubscription />}
                        />
                        <Route
                          path="approvals"
                          element={<SuperAdminApprovals />}
                        />
                        <Route
                          path="subscriptions"
                          element={<SuperAdminSubscriptions />}
                        />
                        <Route
                          path="configs"
                          element={<MathTemplateManager />}
                        />
                      </Route>

                      {/* Protected Admin Routes with Sidebar */}
                      <Route
                        path="/"
                        element={
                          <ProtectedRoute allowedRoles={['CUSTOMER_ADMIN']}>
                            <MainLayout />
                          </ProtectedRoute>
                        }
                      >
                        <Route index element={<Dashboard />} />
                        <Route path="admin/providers" element={<Providers />} />
                        <Route path="admin/payrolls" element={<Payrolls />} />
                        <Route path="admin/reports" element={<Reports />} />
                        <Route path="admin/settings" element={<Settings />} />
                      </Route>

                      {/* Provider Routes */}
                      <Route
                        path="/provider"
                        element={
                          <ProtectedRoute allowedRoles={['PROVIDER']}>
                            <MainLayout />
                          </ProtectedRoute>
                        }
                      >
                        <Route index element={<ProviderPayments />} />
                      </Route>

                      {/* Standalone Employee Route - Provider */}
                      <Route
                        path="/employee/:id"
                        element={
                          <ProtectedRoute allowedRoles={['PROVIDER']}>
                            <EmployeeView />
                          </ProtectedRoute>
                        }
                      />

                      {/* Catch all */}
                      <Route path="*" element={<Navigate to="/" replace />} />
                    </Routes>
                  </ThemeContextProvider>
                }
              />
            </Routes>
          </AuthProvider>
        </QueryClientProvider>
      </SnackbarProvider>
    </BrowserRouter>
  )
}

export default App
