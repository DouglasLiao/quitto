"""
Centralized machine-readable message keys for API responses and validation errors.

Every API error and success response returns a key under ``error.*`` or
``success.*`` so the frontend can resolve localized text via i18n without
depending on hardcoded backend prose.
"""


class ErrorMessages:
    # Generic / HTTP defaults
    VALIDATION_ERROR = "error.validation_error"
    NOT_AUTHENTICATED = "error.not_authenticated"
    PERMISSION_DENIED = "error.permission_denied"
    NOT_FOUND = "error.not_found"
    METHOD_NOT_ALLOWED = "error.method_not_allowed"
    CONFLICT = "error.conflict"
    THROTTLED = "error.throttled"
    SERVER_ERROR = "error.server_error"
    GENERIC = "error.generic"

    # Field / common validation
    VALIDATION_REQUIRED = "error.validation_required"
    VALIDATION_INVALID_VALUE = "error.validation_invalid_value"
    VALIDATION_NEGATIVE_VALUE = "error.validation_negative_value"
    VALIDATION_PERCENTAGE_OUT_OF_RANGE = "error.validation_percentage_out_of_range"
    INVALID_DATE_FORMAT = "error.invalid_date_format"
    INVALID_REFERENCE_MONTH_FORMAT = "error.invalid_reference_month_format"

    # Auth & user
    AUTH_PASSWORDS_REQUIRED = "error.auth_passwords_required"
    AUTH_INVALID_OLD_PASSWORD = "error.auth_invalid_old_password"
    AUTH_EMAIL_ALREADY_REGISTERED = "error.auth_email_already_registered"
    AUTH_PASSWORDS_MISMATCH = "error.auth_passwords_mismatch"
    AUTH_REGISTER_FAILED = "error.auth_register_failed"
    AUTH_INVALID_RESET_TOKEN = "error.auth_invalid_reset_token"
    USER_TIMEOUT_REQUIRED = "error.user_timeout_required"
    USER_TIMEOUT_INVALID = "error.user_timeout_invalid"

    # Company & subscription
    COMPANY_NOT_FOUND = "error.company_not_found"
    COMPANY_SUPER_ADMIN_UNDELETABLE = "error.company_super_admin_undeletable"
    COMPANY_ADMIN_FIELDS_REQUIRED = "error.company_admin_fields_required"
    SUBSCRIPTION_ERROR = "error.subscription_error"

    # Provider
    PROVIDER_NOT_FOUND = "error.provider_not_found"
    PROVIDER_LIMIT_REACHED = "error.provider_limit_reached"
    PROVIDER_VT_FARE_LIMIT_EXCEEDED = "error.provider_vt_fare_limit_exceeded"

    # Payroll
    PAYROLL_NOT_FOUND = "error.payroll_not_found"
    PAYROLL_DELETE_ONLY_DRAFT = "error.payroll_delete_only_draft"
    PAYROLL_CREATE_PROVIDER_FORBIDDEN = "error.payroll_create_provider_forbidden"
    PAYROLL_INVALID_ACTION = "error.payroll_invalid_action"
    PAYROLL_OPERATION_FAILED = "error.payroll_operation_failed"
    PAYROLL_ALREADY_EXISTS = "error.payroll_already_exists"
    PAYROLL_EDIT_ONLY_DRAFT = "error.payroll_edit_only_draft"
    PAYROLL_INVALID_TRANSITION = "error.payroll_invalid_transition"
    PAYROLL_CONCURRENT_UPDATE = "error.payroll_concurrent_update"

    # Reports & dashboard
    CUSTOMER_ADMIN_ONLY = "error.customer_admin_only"
    DASHBOARD_ADMIN_ONLY = "error.dashboard_admin_only"
    REPORT_REFERENCE_MONTH_REQUIRED = "error.report_reference_month_required"
    REPORT_MONTH_AND_EMAIL_REQUIRED = "error.report_month_and_email_required"
    REPORT_EMAIL_FAILED = "error.report_email_failed"
    REPORT_GENERATION_FAILED = "error.report_generation_failed"

    # Templates & configuration
    TEMPLATE_NOT_FOUND = "error.template_not_found"
    TEMPLATE_DEFAULT_IMMUTABLE = "error.template_default_immutable"
    TEMPLATE_DEFAULT_UNDELETABLE = "error.template_default_undeletable"
    CONFIG_APPLY_TEMPLATE_PARAMS_REQUIRED = "error.config_apply_template_params_required"


class SuccessMessages:
    # Auth & user
    AUTH_PASSWORD_CHANGED = "success.auth_password_changed"
    AUTH_LOGGED_OUT = "success.auth_logged_out"
    AUTH_TOKEN_REFRESHED = "success.auth_token_refreshed"
    AUTH_ACCOUNT_CREATED_PENDING = "success.auth_account_created_pending"
    AUTH_PASSWORD_RESET_SENT = "success.auth_password_reset_sent"
    AUTH_PASSWORD_RESET_CONFIRMED = "success.auth_password_reset_confirmed"
    USER_TIMEOUT_UPDATED = "success.user_timeout_updated"

    # Company
    COMPANY_APPROVED = "success.company_approved"
    COMPANY_ALREADY_ACTIVE = "success.company_already_active"
    COMPANY_ACTIVATED = "success.company_activated"
    COMPANY_DEACTIVATED = "success.company_deactivated"
    COMPANY_REJECTED = "success.company_rejected"

    # Reports
    REPORT_EMAIL_SENT = "success.report_email_sent"
