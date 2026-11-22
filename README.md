# Baladiya-Trust (Track 4) : DS2 2026-2027

Budget participatif municipal (quadratic voting) et suivi géo-vérifié des
travaux publics en Tunisie. Backend Django 6 multi-protocole :
REST (DRF), GraphQL (Strawberry) et gRPC.

**Section :** BI1 | **Groupe :** 3 | **Membres :** SARRA_LHIOUI,SAMAR_SAAMALI,INES_JENDOUBI,MARIEM_LAZZEM,EMNA_BEN_FADHEL

## 1. Contenu livré (Week 1)

- Modèles Django 6 (`TextChoices`, index, contraintes) et `StakeholderUser` à 4 rôles
- JWT personnalisé (claims `role`, `governorate`, `wallet_address`) et permissions par rôle
- API REST sous `/api/v1/` (filtres, pagination, codes HTTP)
- GraphQL sous `/graphql/` avec DataLoader (pas de requêtes N+1) protégé par JWT
- gRPC (`protos/tunisovereign.proto`) et simulateur de télémétrie avec anomalies injectées
- Diagrammes UML dans `docs/uml/`

## 2. Prérequis

- Python 3.14 
- Docker Desktop
- Git

## 3. Installation

```bash
git clone https://github.com/Sarra42839/baladiya_trust.git
cd baladiya_trust
pip install pipenv
pipenv install
pipenv shell
copy .env.example .env             # Linux/Mac : cp .env.example .env
```

Alternative sans Pipenv : `pip install -r requirements.txt`.

## 4. Lancement

```bash
pipenv shell
docker compose up -d db redis
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Dans un second terminal, pour la télémétrie :

```bash
pipenv shell
python grpc_service/server.py
```

Dans un troisième terminal :

```bash
pipenv shell
python simulator/tunisian_simulator.py --projects RD-001 SCH-002 --inject
```

## 5. Adresses

| Service | URL |
|---|---|
| Administration Django | http://127.0.0.1:8000/admin/ |
| API REST | http://127.0.0.1:8000/api/v1/ |
| GraphQL (GraphiQL) | http://127.0.0.1:8000/graphql/ |
| gRPC | localhost:50051 |

PostgreSQL est exposé sur le port **5433** de la machine (5432 dans le conteneur).

## 6. Comptes de démonstration

Créés par `python manage.py seed_demo`. Mot de passe commun : `Demo#Baladiya2026`

| Utilisateur | Rôle |
|---|---|
| demo_citizen | CITIZEN |
| demo_auditor | MUNICIPAL_AUDITOR |
| demo_admin | NATIONAL_ADMIN (accès admin Django) |
| demo_agent | AGENT_SERVICE |

## 7. Authentification

```bash
POST /api/auth/register/   (crée toujours un CITIZEN)
POST /api/auth/login/      (retourne access + refresh)
POST /api/auth/refresh/
```

Header à envoyer : `Authorization: Bearer <access>` (valide 30 minutes).
Le rôle n'est pas modifiable à l'inscription : seul un administrateur peut le changer.

## 8. Droits par rôle

| Action | CITIZEN | MUNICIPAL_AUDITOR | NATIONAL_ADMIN | AGENT_SERVICE |
|---|---|---|---|---|
| Lire communes, projets, tranches, anomalies | oui | oui | oui | oui |
| Créer une proposition | oui | oui | oui | oui |
| Voter | oui | non | non | non |
| Gérer les communes | non | non | oui | non |
| Créer projets, tranches, télémétrie | non | oui | oui | oui |
| Écrire des anomalies | non | non | oui | oui |
| Écrire des reçus ZK | non | non | oui | oui |

## 9. Vote quadratique

N votes sur une proposition coûtent N² crédits. Chaque utilisateur dispose de
100 crédits (`voice_credits`) et de 10 votes maximum par proposition.

## 10.  le template 

| Template (Track 1) | Baladiya-Trust |
|---|---|
| CooperativeUnit | Municipality |
| ResourceNodePlot | PublicWorksProject |
| TelemetryReading | ProgressReading |
| AnomalyAndForecastEvent | AnomalyEvent |
| COOP_MEMBER | CITIZEN |
| REGIONAL_AUDITOR | MUNICIPAL_AUDITOR |
| node_code (proto) | project_code |
| forecasted_deficit_24h | forecasted_delay_days |
| MOISTURE, FLOW, TEMP, STOCK | PROGRESS, SPEND, VOTE_VEL |

Autres ajouts : `Proposal`, `Vote`, `BudgetTranche`, champ `voice_credits`.

Ajout sur AgentLoopExecution : champ optionnel `project` (lien vers le chantier), pour la requête GraphQL imbriquée.
Noms des endpoints : `cooperatives` du guide devient `municipalities`. Classes de permission : IsCoopMember devient IsCitizen, IsRegionalAuditor devient IsMunicipalAuditor.

## 11. Données de télémétrie

Le simulateur utilise une graine fixe (`--seed 42`) : mêmes données à chaque
exécution. Il simule le cycle jour/nuit (chantier actif de 7 h à 17 h, pas le
dimanche), un cycle saisonnier (séance unique en juillet-août, pluies de
décembre à février, soirées de vote plus actives en été) et deux anomalies
injectées avec `--inject` : un chantier à l'arrêt (premier projet) et une rafale
de faux votes (dernier projet). La vérité terrain est écrite dans
`simulator/ground_truth.json` pour l'évaluation Precision/Recall/F1 du Week 2.

Options : `--start AAAA-MM-JJ`, `--days N`, `--hours N`, `--seed N`, `--dry-run`
(affiche l'avancement moyen par heure sans envoyer de données).

## 12. Tests

```bash
python manage.py test
```

## 13. Structure

```
civic/            modèles, API REST, GraphQL, permissions
config/           réglages Django
protos/           contrat gRPC (tunisovereign.proto)
grpc_service/     serveur gRPC et stubs générés
simulator/        simulateur de télémétrie
docs/uml/         diagrammes UML
agent/ mcp_server/ contracts/ dashboard/ workflows/   (autres membres du groupe)
```