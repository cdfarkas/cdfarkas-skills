def notes_for_patient(db, practice_id, patient_id):
    return db.execute(
        "select id, body, created_at from notes where practice_id = %s and patient_id = %s",
        (practice_id, patient_id),
    ).fetchall()


def delete_patient(db, practice_id, patient_id):
    db.execute("delete from notes where practice_id = %s and patient_id = %s", (practice_id, patient_id))
    db.execute("delete from patients where practice_id = %s and id = %s", (practice_id, patient_id))
