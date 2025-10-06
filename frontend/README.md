Dwell frontend (minimal)

This is a tiny React + Vite scaffold that demonstrates a simple tenant message form which posts to the backend triage endpoint and displays results.

How to run (PowerShell):

```powershell
cd frontend
npm install
npm run dev
```

Note: The frontend expects the backend at http://localhost:8000. Update `src/api.ts` if different.

This UI now uses Material UI and React Router. After editing `package.json` to include MUI and router, run:

```powershell
cd frontend
npm install
npm run dev
```

If you already ran `npm install` before the dependency changes, run it again to pull in `@mui/material`, `@mui/icons-material`, `@emotion/*`, `react-router-dom`, and `axios`.
