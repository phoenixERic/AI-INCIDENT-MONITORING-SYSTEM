# AI Incident Response Agent

## Folder structure
```
agent/          -- the AI agent (standalone container, own Dockerfile + requirements)
  agent.py            5-stage reasoning pipeline: Observe -> Hypothesize ->
                       Investigate -> Conclude -> Report -> Human Feedback
  store.py            Long-term incident history (Postgres)
  prometheus_tool.py  Lets the agent query Prometheus for evidence
  webhook_listener.py Listens for alerts, triggers the agent automatically

app/            -- the demo service the agent monitors (separate container)
  simple_app.py       FastAPI app with endpoints that can be broken on demand

dags/           -- Airflow DAG for scheduled (non-interactive) agent runs

alert_rules.yml       Defines what counts as an incident (error rate, latency)
alertmanager.yml      Routes fired alerts to the agent's webhook
prometheus.yml        Scrape + alerting config
docker-compose.yml    Runs everything together
```

## Quick start
```bash
export OPENAI_API_KEY=your_key
export LANGFUSE_PUBLIC_KEY=your_key
export LANGFUSE_SECRET_KEY=your_key
export LANGFUSE_HOST=https://cloud.langfuse.com

docker compose up -d --build
```

## Trigger an incident and watch the agent react automatically
```bash
curl "http://localhost:8000/orders/1?break_as=error"   # repeat a few times
docker compose logs agent                                # watch it investigate
docker compose exec agent python store.py                # see it saved to Postgres
```

## Manual, interactive run (with the y/n human-feedback step)
```bash
docker compose exec agent python agent.py
```

## URLs
- App: http://localhost:8000
- Prometheus: http://localhost:9090
- Alertmanager: http://localhost:9093
- Grafana: http://localhost:3000 (admin/admin)
- Postgres: localhost:5432 (postgres/postgres/incidents)
And also i need the agent to  find the rca and ask the human wether its correct   and asks him to log the rca and if the agent finds the similar issue before , it can actually serach from the similar issues which are reported before , wt u think is the better idea for storing all the incidents noticed in the graph database or in the vector database so that we can retrive similar incidents which are logged 