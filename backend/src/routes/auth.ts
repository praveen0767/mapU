import { Router } from 'express';
import bcrypt from 'bcryptjs';
import jwt from 'jsonwebtoken';
import { z } from 'zod';
import { env } from '../config/env.js';
import { getDb } from '../db/connection.js';
import { authenticate } from '../middleware/auth.js';
import { AppError } from '../utils/errors.js';

const router = Router();

const loginSchema = z.object({
  email: z.string().email('Valid email is required'),
  password: z.string().min(1, 'Password is required'),
});

router.post('/login', (req, res, next) => {
  try {
    const { email, password } = loginSchema.parse(req.body);
    const db = getDb();

    const user = db
      .prepare('SELECT id, full_name, email, password_hash, role, is_active FROM users WHERE email = ?')
      .get(email.trim()) as
      | {
          id: number;
          full_name: string;
          email: string;
          password_hash: string;
          role: 'admin' | 'coordinator';
          is_active: number;
        }
      | undefined;

    if (!user || !bcrypt.compareSync(password, user.password_hash)) {
      throw new AppError(401, 'INVALID_CREDENTIALS', 'Invalid email or password.');
    }

    if (user.is_active !== 1) {
      throw new AppError(403, 'ACCOUNT_INACTIVE', 'Your account is deactivated. Please contact an administrator.');
    }

    const token = jwt.sign(
      { sub: user.id, email: user.email, role: user.role },
      env.jwtSecret,
      { expiresIn: env.jwtExpiresIn as jwt.SignOptions['expiresIn'] }
    );

    res.json({
      token,
      user: {
        id: user.id,
        fullName: user.full_name,
        email: user.email,
        role: user.role,
      },
    });
  } catch (err) {
    next(err);
  }
});

router.post('/logout', authenticate, (_req, res) => {
  // Stateless JWT logout; client clears token. Endpoint provided for API completeness.
  res.json({ message: 'Logged out successfully.' });
});

router.get('/me', authenticate, (req, res) => {
  res.json({ user: req.user });
});

export default router;
