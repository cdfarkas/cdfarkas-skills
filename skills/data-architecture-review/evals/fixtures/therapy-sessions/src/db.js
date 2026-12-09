const { Pool } = require('pg');

const pool = new Pool({ connectionString: process.env.DATABASE_URL });

async function withPractice(practiceId, work) {
  const client = await pool.connect();
  try {
    await client.query('begin');
    await client.query("select set_config('app.practice_id', $1, true)", [practiceId]);
    const result = await work(client);
    await client.query('commit');
    return result;
  } catch (err) {
    await client.query('rollback');
    throw err;
  } finally {
    client.release();
  }
}

module.exports = { withPractice };
