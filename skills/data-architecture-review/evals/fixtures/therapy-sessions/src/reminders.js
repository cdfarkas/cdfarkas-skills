const { withPractice } = require('./db');

async function sendReminders(practiceId, sms) {
  await withPractice(practiceId, async (db) => {
    const { rows } = await db.query(
      "select s.id, p.guardian_phone from sessions s join patients p on p.id = s.patient_id where s.starts_at::date = current_date + 1 and s.status = 'planned'"
    );
    for (const row of rows) {
      await sms.send(row.guardian_phone, 'Reminder: speech therapy session tomorrow.');
    }
  });
}

module.exports = { sendReminders };
