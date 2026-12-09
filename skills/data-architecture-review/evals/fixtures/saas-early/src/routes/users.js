const router = require('express').Router();
const { pool } = require('../db');

router.delete('/:id', async (req, res) => {
  if (req.user.role !== 'admin') return res.sendStatus(403);
  await pool.query('update users set deleted_at = now() where id = $1', [req.params.id]);
  res.sendStatus(204);
});

module.exports = router;
