# Environment Variables Configuration

This project uses environment variables for configuration, allowing different settings for development and production.

## Local Setup (Development)

1. Copy the example file:

```bash
cp .env.example .env
```

2. The `.env` file is already configured for local development:

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_APP_ENV=development
```

## Production Setup

1. Create a `.env.production` file:

```bash
cp .env.production.example .env.production
```

2. Update it with your production API URL:

```env
VITE_API_BASE_URL=https://yourdomain.com/api
VITE_APP_ENV=production
```

## Available Variables

### `VITE_API_BASE_URL`

- **Description**: Backend API base URL
- **Development**: `http://localhost:8000/api`
- **Production**: Your production server URL
- **Required**: No (falls back to localhost)

### `VITE_APP_ENV`

- **Description**: Application environment
- **Values**: `development` | `production`
- **Required**: No

## Production Build

When building for production, Vite will automatically use variables from `.env.production`:

```bash
npm run build
```

## Security

**IMPORTANT**:

- Never commit `.env` or `.env.production` files to Git
- Only `.example` files should be committed
- Variables prefixed with `VITE_` are exposed in client-side code
- Do not put sensitive information (passwords, tokens) in `VITE_*` variables

## Accessing in Code

```typescript
// Access environment variables
const apiUrl = import.meta.env.VITE_API_BASE_URL
const env = import.meta.env.VITE_APP_ENV

// Check mode
const isDev = import.meta.env.DEV
const isProd = import.meta.env.PROD
```

## Troubleshooting

### Variable is not being read

1. Make sure the variable has the `VITE_` prefix
2. Restart the dev server after changing `.env`
3. Clear cache: `rm -rf node_modules/.vite`

### Production build does not use correct variables

1. Check if `.env.production` exists
2. Make sure you are running `npm run build` (not `npm run dev`)
