# Application Flow and Logic: Payroll System (PJ Payroll)

This document maps every feature, flow and the overall logic of the payroll
system for PJ contractors (*Pessoa Jurídica* — Brazilian company-to-company
service contracts).

## 1. Overview

The system simplifies, automates and audits the whole process of computing and
paying B2B (PJ) contractors, from registering companies and service providers
through to e-mailing receipts and producing the final reports.

## 2. System actors

- **Super Admin:** full access to the platform; manages subsidiary companies and
  audits overall payments and system configuration.
- **Company Admin:** manages the providers, the calculation templates and the
  payrolls of their own company only.
- **Provider:** may be able to view their own payment receipts or history (where
  the frontend enables it).

## 3. Main features and logic

### 3.1. Entity management

- **Companies:** register several companies (CNPJs) under the same account. Each
  company can have custom business-day rules (e.g. commercial calendar vs. a
  fixed 30-day month).
- **Providers:** register contracts, the monthly fee (`monthly_value`), the
  transport voucher configuration (`vt_enabled`, `vt_fare`,
  `vt_trips_per_day`), and the default payment methods.
- **Math templates:** create reusable models holding the default rules and
  variables that can be applied to payrolls, which keeps the system workable for
  large teams.

### 3.2. Payroll calculation logic (payroll engine)

The calculation engine processes:

- **Proportional salary:** based on absences and on the month's configured
  business days (Workalendar vs. the 30-day rule).
- **Automatic discounts:** absences and occasional manual discounts.
- **Automatic/manual additions:** overtime (parameterized by the agreed
  percentage), bonuses, transport voucher.
- **Taxes and fees:** INSS/IRRF computations or invoice-issuing fees, where
  retentions are configured.
- _The logic is unified behind robust backend services (Django), with strong
  test coverage (unit and e2e) and Clean Architecture._

### 3.3. Payroll lifecycle (flow)

1. **Monthly setup:** the admin picks the reference month/year.
2. **Generation / template application:** the system fills the payroll for each
   provider from their contract (base value).
3. **Variable entries:** the admin enters the month's variables for each
   provider (overtime, absences, and so on).
4. **Validation (preview):** the calculations are simulated on the fly and the
   system shows the net amount payable.
5. **Audit:** the calculations are reviewed against the payment policies to
   ensure there are no anomalies.
6. **Approval and payment:** the admin approves the payroll and the status moves
   to "Paid".
7. **Communication:** a notification (e-mail service) goes out with a detailed
   receipt (PDF/HTML) to the provider, confirming the deposit.

### 3.4. Architecture and services

The infrastructure uses a robust monolithic approach with logical separation by
domain:

- **Backend (Django REST Framework):** separate route groups (users API,
  core/site manage, auth). Heavy use of the `Services`/`UseCases` pattern and
  CQRS.
- **Frontend (React + Vite + TypeScript):** a UI rich in custom components
  (Material UI/Tailwind) with server state managed through React Query.
- **E-mail service:** the module responsible for sending closing PDFs to the
  providers. Configured with MailHog for testing.

## 4. Product differentiators (value proposition)

- **No manual errors:** every transport voucher, absence and overtime entry
  applies to the scheduled daily base.
- **Simple multi-tenancy:** a good fit for startups/agencies with several CNPJs
  or subsidiaries.
- **Security and logging:** every change to registration data or to the
  calculations is logged.
- **Speed:** with templates and bulk actions, a payroll closes in minutes.
