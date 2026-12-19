import type { NextFunction, Request, Response } from 'express';
import { ZodError } from 'zod';

export class AppError extends Error {
  public readonly statusCode: number;
  public readonly code: string;
  public readonly details?: unknown;

  constructor(statusCode: number, code: string, message: string, details?: unknown) {
    super(message);
    this.statusCode = statusCode;
    this.code = code;
    this.details = details;
  }
}

export function errorHandler(
  err: unknown,
  req: Request,
  res: Response,
  _next: NextFunction
): void {
  if (err instanceof AppError) {
    res.status(err.statusCode).json({
      error: {
        code: err.code,
        message: err.message,
        details: err.details,
      },
    });
    return;
  }

  if (err instanceof ZodError) {
    res.status(400).json({
      error: {
        code: 'VALIDATION_ERROR',
        message: 'Invalid request data',
        details: err.issues.map((i) => ({
          path: i.path.join('.'),
          message: i.message,
        })),
      },
    });
    return;
  }

  // Handle SQLite constraint errors cleanly
  const sqliteErr = err as { code?: string; message?: string };
  if (sqliteErr?.code === 'SQLITE_CONSTRAINT_UNIQUE') {
    res.status(409).json({
      error: {
        code: 'DUPLICATE_RECORD',
        message: 'A record with the same unique identifier already exists.',
      },
    });
    return;
  }

  if (sqliteErr?.code?.startsWith('SQLITE_CONSTRAINT')) {
    res.status(400).json({
      error: {
        code: 'CONSTRAINT_ERROR',
        message: 'Database constraint violation.',
      },
    });
    return;
  }

  console.error(`[ERROR] ${req.method} ${req.originalUrl}:`, err);
  res.status(500).json({
    error: {
      code: 'INTERNAL_SERVER_ERROR',
      message: 'An unexpected server error occurred.',
    },
  });
}
