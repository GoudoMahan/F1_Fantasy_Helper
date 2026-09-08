import { access } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, dirname, extname, resolve } from "node:path";

export default async function globalTeardown(): Promise<void> {
  const configuredPath = process.env.F1FH_E2E_DATABASE_PATH;
  const cleanupToken = process.env.F1FH_E2E_CLEANUP_TOKEN;
  if (configuredPath === undefined) {
    throw new Error("F1FH_E2E_DATABASE_PATH was not set by Playwright configuration");
  }
  if (cleanupToken === undefined) {
    throw new Error("F1FH_E2E_CLEANUP_TOKEN was not set by Playwright configuration");
  }
  const databasePath = validatedDatabasePath(configuredPath);
  const response = await fetch("http://127.0.0.1:8000/api/e2e/cleanup", {
    method: "POST",
    headers: { "X-E2E-Cleanup-Token": cleanupToken },
  });
  if (!response.ok) throw new Error(`E2E database cleanup failed with ${response.status}`);
  const remaining = await Promise.all([
    fileExists(databasePath),
    fileExists(`${databasePath}-wal`),
    fileExists(`${databasePath}-shm`),
  ]);
  if (remaining.some(Boolean)) throw new Error("E2E database cleanup left SQLite files behind");
}

function validatedDatabasePath(value: string): string {
  const target = resolve(value);
  if (
    dirname(target) !== resolve(tmpdir()) ||
    !basename(target).startsWith("f1fh-e2e-") ||
    extname(target) !== ".db"
  ) {
    throw new Error("Refusing to remove a database outside the isolated E2E path");
  }
  return target;
}

async function fileExists(path: string): Promise<boolean> {
  try {
    await access(path);
    return true;
  } catch (error) {
    if (isMissingFile(error)) return false;
    throw error;
  }
}

function isMissingFile(error: unknown): error is NodeJS.ErrnoException {
  return error instanceof Error && "code" in error && error.code === "ENOENT";
}
