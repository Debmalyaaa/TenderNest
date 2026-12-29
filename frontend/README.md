# TenderNest frontend

[Open the dashboard](https://tender-nest.vercel.app/) ? [Backend setup](../README.md#getting-started)

The dashboard uses Next.js, React and TypeScript. It connects to FastAPI for document imports, source matching, chat, review and export.

## Local development

Start the backend first. From this directory, run

```sh
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000/). The default API origin is `http://127.0.0.1:8000`. To change it, copy [.env.example](.env.example) to `.env.local`, set `NEXT_PUBLIC_API_URL` and restart Next.js.

## Deployment

Vercel builds the `frontend` directory. Set `NEXT_PUBLIC_API_URL` to `https://tendernest-api.onrender.com` before building. Keep provider keys on the backend. The [Render service](../render.yaml) must allow the frontend origin through `CORS_ORIGINS`.

Run `npm run lint`, `npm run check:openui` and `npm run build` to check changes.
