import fs from "node:fs";
import path from "node:path";
import type { IncomingMessage, ServerResponse } from "node:http";
import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";

const SAFE_AGGREGATE_PATH_RE = /^(manifest\.json|teams\/[A-Za-z0-9_-]+\.json)$/;

function serveLocalAggregate(
  req: IncomingMessage,
  res: ServerResponse,
  next: () => void,
): void {
  if (req.method !== "GET" && req.method !== "HEAD") {
    next();
    return;
  }
  const rawUrl = req.url ?? "";
  const pathname = rawUrl.split("?")[0] ?? "";
  const prefix = "/data/aggregate/";
  if (!pathname.startsWith(prefix)) {
    next();
    return;
  }
  const relPath = pathname.slice(prefix.length);
  if (!SAFE_AGGREGATE_PATH_RE.test(relPath)) {
    res.statusCode = 400;
    res.setHeader("Content-Type", "text/plain; charset=utf-8");
    res.end("Invalid aggregate data path");
    return;
  }
  const rootDir = path.resolve(import.meta.dirname, "../data/aggregate");
  const targetPath = path.resolve(rootDir, relPath);
  if (!targetPath.startsWith(`${rootDir}${path.sep}`)) {
    res.statusCode = 403;
    res.end("Forbidden");
    return;
  }
  if (!fs.existsSync(targetPath) || !fs.statSync(targetPath).isFile()) {
    next();
    return;
  }
  res.statusCode = 200;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Content-Type-Options", "nosniff");
  if (req.method === "HEAD") {
    res.end();
    return;
  }
  fs.createReadStream(targetPath).pipe(res);
}

function localAggregateBridgePlugin(): Plugin {
  return {
    name: "tell-local-aggregate-bridge",
    configureServer(server) {
      server.middlewares.use(serveLocalAggregate);
    },
    configurePreviewServer(server) {
      server.middlewares.use(serveLocalAggregate);
    },
    transformIndexHtml: {
      order: "pre",
      handler(html, ctx) {
        // Only relax CSP during local `vite dev` so Vite's HMR <style> and React Refresh preamble work.
        // Production builds (`vite build`) keep the strict `style-src 'self'; script-src 'self'` CSP untouched.
        if (!ctx.server) {
          return html;
        }
        return html.replace(
          "script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self';",
          "script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ws: wss:;",
        );
      },
    },
  };
}

export default defineConfig({
  base: "./",
  plugins: [react(), localAggregateBridgePlugin()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/__tests__/setup.ts"],
  },
});
