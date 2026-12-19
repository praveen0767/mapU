import { Router, type Request } from 'express';
import { authenticate, requireAdmin } from '../middleware/auth.js';
import {
  getAnalyticsOverview,
  getAreaCoverage,
  getSubmissionTrends,
  getTopOptionCountsByCategory,
  getVisitComparison,
  type AnalyticsFilters,
} from '../services/analyticsService.js';

const router = Router();

router.use(authenticate, requireAdmin);

function parseFilters(req: Request): AnalyticsFilters {
  const startDate = typeof req.query.startDate === 'string' && req.query.startDate ? req.query.startDate : undefined;
  const endDate = typeof req.query.endDate === 'string' && req.query.endDate ? req.query.endDate : undefined;
  const areaId = req.query.areaId ? Number(req.query.areaId) : undefined;
  const coordinatorId = req.query.coordinatorId ? Number(req.query.coordinatorId) : undefined;
  const vn = req.query.visitNumber ? Number(req.query.visitNumber) : undefined;
  const visitNumber = vn === 1 || vn === 2 ? vn : undefined;

  return { startDate, endDate, areaId, coordinatorId, visitNumber };
}

router.get('/overview', (req, res, next) => {
  try {
    const filters = parseFilters(req);
    res.json({ overview: getAnalyticsOverview(filters) });
  } catch (err) {
    next(err);
  }
});

router.get('/areas', (req, res, next) => {
  try {
    const filters = parseFilters(req);
    res.json({ areas: getAreaCoverage(filters) });
  } catch (err) {
    next(err);
  }
});

router.get('/problems', (req, res, next) => {
  try {
    const filters = parseFilters(req);
    res.json({ problems: getTopOptionCountsByCategory('Problems', filters) });
  } catch (err) {
    next(err);
  }
});

router.get('/benefits', (req, res, next) => {
  try {
    const filters = parseFilters(req);
    res.json({ benefits: getTopOptionCountsByCategory('Benefits', filters) });
  } catch (err) {
    next(err);
  }
});

router.get('/visit-comparison', (req, res, next) => {
  try {
    const filters = parseFilters(req);
    res.json({ comparison: getVisitComparison(filters) });
  } catch (err) {
    next(err);
  }
});

router.get('/trends', (req, res, next) => {
  try {
    const filters = parseFilters(req);
    res.json({ trends: getSubmissionTrends(filters) });
  } catch (err) {
    next(err);
  }
});

export default router;
