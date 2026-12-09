const express = require('express');
const { pool } = require('./db');
const logger = require('./logger');
const posthog = require('./analytics');

const app = express();
app.use(express.json());

app.use(async (req, res, next) => {
  const orgId = req.headers['x-org-id'];
  await pool.query("select set_config('app.org_id', $1, false)", [orgId]);
  next();
});

app.post('/login', async (req, res) => {
  const user = await findUser(req.body.email, req.body.password);
  logger.info(`login ok for ${user.email}`);
  posthog.capture({ distinctId: user.id, event: 'login' });
  res.json({ token: sign(user) });
});

app.use('/users', require('./routes/users'));
app.listen(3000);
