import logging

from openai import OpenAI

client = OpenAI()


def summarize(note, patient):
    logging.info("summarizing note for patient %s", patient.full_name)
    reply = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Résume cette note de suivi : " + note.body}],
    )
    return reply.choices[0].message.content
