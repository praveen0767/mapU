import type { NextFunction, Request, Response } from 'express';
import jwt from 'jsonwebtoken';
import { env } from '../config/env.js';
import { getDb } from '../db/connection.js';
import { AppError } from '../utils/errors.js';

export interface AuthUser {
  id: number;
  email: string;
  fullName: string;
  role: 'admin' | 'coordinator';
}

declare global {
  namespace Express {
    interface Request {
      user?: AuthUser;
    }
  }
}

interface JwtPayload {
  sub: number;
  email: string;
  role: 'admin' | 'coordinator';
}

export function authenticate(req: Request, _res: Response, next: NextFunction): void {
  const authHeader = req.headers.authorization;
  if (!authHeader || !authHeader.startsWith('Bearer ')) {
    next(new AppError(401, 'UNAUTHORIZED', 'Authentication token is required.'));
    return;
  }

  const token = authHeader.slice(7).trim();
  if (!token) {
    next(new AppError(401, 'UNAUTHORIZED', 'Authentication token is required.'));
    return;
  }

  try {
    const decoded = jwt.verify(token, env.jwtSecret) as unknown as JwtPayload;
    const db = getDb();
    const userRow = db
      .prepare('SELECT id, full_name, email, role, is_active FROM users WHERE id = ?')
      .get(decoded.sub) as
      | { id: number; full_name: string; email: string; role: 'admin' | 'coordinator'; is_active: number }
      | undefined;

    if (!userRow) {
      next(new AppError(401, 'UNAUTHORIZED', 'User account no longer exists.'));
      return;
    }

    if (userRow.is_active !== 1) {
      next(new AppError(403, 'ACCOUNT_INACTIVE', 'Your account has been deactivated. Contact an administrator.'));
      return;
    }

    req.user = {
      id: userRow.id,
      email: userRow.email,
      fullName: userRow.full_name,
      role: userRow.role,
    };
    next();
  } catch {
    next(new AppError(401, 'INVALID_TOKEN', 'Invalid or expired authentication token.'));
  }
}

export function requireAdmin(req: Request, _res: Response, next: NextFunction): void {
  if (!req.user) {
    next(new AppError(401, 'UNAUTHORIZED', 'Authentication required.'));
    return;
  }
  if (req.user.role !== 'admin') {
    next(new AppError(403, 'FORBIDDEN', 'Administrator privileges are required for this action.'));
    return;
  }
  next();
}
