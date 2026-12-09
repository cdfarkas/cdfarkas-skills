const { pool } = require('./db');

async function attach(taskId, path) {
  const { rows } = await pool.query('select lo_import($1) as oid', [path]);
  await pool.query('update tasks set attachment_oid = $1 where id = $2', [rows[0].oid, taskId]);
}

module.exports = { attach };
