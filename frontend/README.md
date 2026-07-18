# Clawchive — Frontend

Search UI and media viewer for Clawchive. Built with Vite + React 19 +
TypeScript, and deployed on Vercel. Talks only to the Clawchive API.

## Setup

```bash
npm install
cp .env.example .env   # then set VITE_API_BASE_URL
```

## Scripts

```bash
npm run dev      # start the dev server
npm run build    # type-check and build for production
npm run lint     # ESLint (Google TypeScript Style Guide via gts) + Prettier
npm run format   # rewrite files with Prettier
npm run preview  # preview the production build
```

## Environment

| Variable            | Description                                                   |
| ------------------- | ------------------------------------------------------------- |
| `VITE_API_BASE_URL` | Base URL of the Clawchive API (e.g. `http://localhost:8000`). |

Read it via `import.meta.env.VITE_API_BASE_URL` (see `src/config.ts`).
