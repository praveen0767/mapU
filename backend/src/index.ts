import express from 'express';
import cors from 'cors';
import path from 'path';
import { fileURLToPath } from 'url';
import { env } from './config/env.js';
import { closeDb, getDb } from './db/connection.js';
import { runMigrations } from './db/migrate.js';
import { seedDatabase } from './db/seed.js';
import authRoutes from './routes/auth.js';
import areaRoutes from './routes/areas.js';
import coordinatorRoutes from './routes/coordinators.js';
import householdRoutes from './routes/households.js';
import assignmentRoutes from './routes/assignments.js';
import surveyRoutes from './routes/surveys.js';
import visitRoutes from './routes/visits.js';
import analyticsRoutes from './routes/analytics.js';
import exportRoutes from './routes/exports.js';
import adminRoutes from './routes/admin.js';
import { errorHandler } from './utils/errors.js';

export function createApp() {
  const app = express();

  app.use(
    cors({
      origin: env.corsOrigin,
      credentials: true,
    })
  );
  app.use(express.json({ limit: '5mb' }));

  app.get('/api/health', (_req, res) => {
    try {
      const db = getDb();
      db.prepare('SELECT 1').get();
      res.json({ status: 'ok', database: 'connected', timestamp: new Date().toISOString() });
    } catch (err) {
      res.status(500).json({ status: 'error', message: 'Database unavailable' });
    }
  });

  app.use('/api/auth', authRoutes);
  app.use('/api/areas', areaRoutes);
  app.use('/api/coordinators', coordinatorRoutes);
  app.use('/api/households', householdRoutes);
  app.use('/api/assignments', assignmentRoutes);
  app.use('/api/surveys', surveyRoutes);
  app.use('/api/visits', visitRoutes);
  app.use('/api/analytics', analyticsRoutes);
  app.use('/api/exports', exportRoutes);
  app.use('/api/admin', adminRoutes);

  app.use((_req, res) => {
    res.status(404).json({ error: { code: 'NOT_FOUND', message: 'API endpoint not found.' } });
  });

  app.use(errorHandler);

  return app;
}

export function startServer() {
  runMigrations();
  seedDatabase();

  const app = createApp();
  const server = app.listen(env.port, () => {
    console.log(`[mapU API] Listening on http://localhost:${env.port}`);
  });

  const shutdown = () => {
    server.close(() => {
      closeDb();
      process.exit(0);
    });
  };

  process.on('SIGINT', shutdown);
  process.on('SIGTERM', shutdown);

  return server;
}

const __filename = fileURLToPath(import.meta.url);
if (process.argv[1] && path.resolve(process.argv[1]) === __filename && process.env.NODE_ENV !== 'test') {
  startServer();
}
