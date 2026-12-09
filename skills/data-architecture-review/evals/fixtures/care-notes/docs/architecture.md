# Architecture

Chaque cabinet (practice) est un client. Les praticiens écrivent des notes de suivi sur leurs patients.

## Rôles RGPD

Nous sommes sous-traitant des cabinets, qui sont responsables de traitement.

## Hébergement

Base PostgreSQL managée chez AWS, région us-east-1.
Les résumés de notes sont générés par l'API OpenAI.
Sauvegardes quotidiennes, conservées 35 jours.
